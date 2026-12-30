"""SQL query and aggregation service for GET /trends and GET /complaints (T004)."""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.orm import Session

from app.models.complaint import Complaint
from app.models.response_plan import ResponsePlan
from app.models.theme import ComplaintTheme, Theme
from app.schemas.read import (
    ComplaintDetail,
    ComplaintListResponse,
    ComplaintSummary,
    ComplaintThemeDetail,
    FilterOptions,
    ResponsePlanBrief,
    TrendBucket,
    TrendsResponse,
    make_narrative_preview,
)

# Explicit safe column list — never load or serialize the 768-float embedding vector.
_SUMMARY_COLUMNS = (
    Complaint.complaint_id,
    Complaint.date_received,
    Complaint.product,
    Complaint.sub_product,
    Complaint.issue,
    Complaint.sub_issue,
    Complaint.company,
    Complaint.state,
    Complaint.zip_code,
    Complaint.submitted_via,
    Complaint.company_response,
    Complaint.timely_response,
    Complaint.narrative,
)


@dataclass(frozen=True)
class ComplaintFilters:
    """Shared optional filter parameters for trends and complaint explorer queries."""

    product: str | None = None
    issue: str | None = None
    state: str | None = None
    theme: str | None = None
    q: str | None = None
    date_from: date | None = None
    date_to: date | None = None


def _escape_like(value: str) -> str:
    """Escape LIKE wildcard characters so user input like '100%' matches literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def apply_complaint_filters(stmt: Select, filters: ComplaintFilters) -> Select:
    """Apply shared WHERE clauses so GET /trends and GET /complaints always agree."""
    if filters.product:
        stmt = stmt.where(Complaint.product == filters.product)
    if filters.issue:
        stmt = stmt.where(Complaint.issue == filters.issue)
    if filters.state:
        if filters.state == "UNKNOWN":
            stmt = stmt.where(or_(Complaint.state.is_(None), Complaint.state == "UNKNOWN"))
        else:
            stmt = stmt.where(Complaint.state == filters.state)
    if filters.theme:
        if filters.theme == "untagged":
            has_any_theme = exists(
                select(1).where(ComplaintTheme.complaint_id == Complaint.complaint_id)
            )
            stmt = stmt.where(~has_any_theme)
        else:
            has_named_theme = exists(
                select(1)
                .select_from(ComplaintTheme)
                .join(Theme, Theme.id == ComplaintTheme.theme_id)
                .where(
                    ComplaintTheme.complaint_id == Complaint.complaint_id,
                    Theme.name == filters.theme,
                )
            )
            stmt = stmt.where(has_named_theme)
    if filters.q and filters.q.strip():
        pattern = f"%{_escape_like(filters.q.strip())}%"
        stmt = stmt.where(
            or_(
                Complaint.complaint_id.ilike(pattern, escape="\\"),
                Complaint.issue.ilike(pattern, escape="\\"),
                Complaint.company.ilike(pattern, escape="\\"),
                Complaint.narrative.ilike(pattern, escape="\\"),
            )
        )
    if filters.date_from:
        stmt = stmt.where(Complaint.date_received >= filters.date_from)
    if filters.date_to:
        stmt = stmt.where(Complaint.date_received <= filters.date_to)
    return stmt


def _fetch_buckets(db: Session, stmt: Select) -> list[TrendBucket]:
    rows = db.execute(stmt).all()
    return [TrendBucket(label=str(label), count=int(count)) for label, count in rows]


def get_trends(
    db: Session,
    filters: ComplaintFilters,
    top_issues: int = 20,
) -> TrendsResponse:
    """Compute grouped complaint counts matching Gold monthly and theme summaries [AC-03]."""
    filtered = apply_complaint_filters(
        select(
            Complaint.complaint_id,
            Complaint.product,
            Complaint.issue,
            Complaint.state,
            Complaint.date_received,
        ),
        filters,
    ).subquery("filtered")

    total = int(db.scalar(select(func.count()).select_from(filtered)) or 0)

    by_product = _fetch_buckets(
        db,
        select(filtered.c.product, func.count().label("cnt"))
        .group_by(filtered.c.product)
        .order_by(func.count().desc(), filtered.c.product.asc()),
    )

    by_issue = _fetch_buckets(
        db,
        select(filtered.c.issue, func.count().label("cnt"))
        .group_by(filtered.c.issue)
        .order_by(func.count().desc(), filtered.c.issue.asc())
        .limit(top_issues),
    )

    state_label = func.coalesce(filtered.c.state, "UNKNOWN").label("state_label")
    by_state = _fetch_buckets(
        db,
        select(state_label, func.count().label("cnt"))
        .group_by(state_label)
        .order_by(func.count().desc(), state_label.asc()),
    )

    month_label = func.to_char(filtered.c.date_received, "YYYY-MM").label("month_label")
    by_month = _fetch_buckets(
        db,
        select(month_label, func.count().label("cnt"))
        .group_by(month_label)
        .order_by(month_label.asc()),
    )

    # Top-1 theme per complaint (highest confidence, tie-break name ASC) matches Gold theme_summary.
    ranked_themes = (
        select(
            ComplaintTheme.complaint_id.label("complaint_id"),
            Theme.name.label("theme_name"),
            func.row_number()
            .over(
                partition_by=ComplaintTheme.complaint_id,
                order_by=(ComplaintTheme.confidence.desc(), Theme.name.asc()),
            )
            .label("rn"),
        )
        .join(Theme, Theme.id == ComplaintTheme.theme_id)
        .subquery("ranked_themes")
    )
    top_theme = func.coalesce(ranked_themes.c.theme_name, "untagged").label("top_theme")
    by_theme = _fetch_buckets(
        db,
        select(top_theme, func.count().label("cnt"))
        .select_from(
            filtered.outerjoin(
                ranked_themes,
                and_(
                    filtered.c.complaint_id == ranked_themes.c.complaint_id,
                    ranked_themes.c.rn == 1,
                ),
            )
        )
        .group_by(top_theme)
        .order_by(func.count().desc(), top_theme.asc()),
    )

    products = list(
        db.scalars(select(Complaint.product).distinct().order_by(Complaint.product.asc()))
    )
    state_opt = func.coalesce(Complaint.state, "UNKNOWN")
    states = list(db.scalars(select(state_opt).distinct().order_by(state_opt.asc())))
    themes = list(db.scalars(select(Theme.name).order_by(Theme.name.asc())))

    return TrendsResponse(
        total_complaints=total,
        by_product=by_product,
        by_issue=by_issue,
        by_state=by_state,
        by_month=by_month,
        by_theme=by_theme,
        available_filters=FilterOptions(products=products, states=states, themes=themes),
    )


def list_complaints(
    db: Session,
    filters: ComplaintFilters,
    page: int = 1,
    page_size: int = 25,
) -> ComplaintListResponse:
    """Return one deterministic page of complaints with batched theme tags."""
    count_stmt = apply_complaint_filters(select(func.count(Complaint.complaint_id)), filters)
    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    rows_stmt = (
        apply_complaint_filters(select(*_SUMMARY_COLUMNS), filters)
        .order_by(Complaint.date_received.desc(), Complaint.complaint_id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    rows = db.execute(rows_stmt).all()

    complaint_ids = [row.complaint_id for row in rows]
    themes_by_id: dict[str, list[str]] = defaultdict(list)
    if complaint_ids:
        theme_rows = db.execute(
            select(ComplaintTheme.complaint_id, Theme.name)
            .join(Theme, Theme.id == ComplaintTheme.theme_id)
            .where(ComplaintTheme.complaint_id.in_(complaint_ids))
            .order_by(ComplaintTheme.confidence.desc(), Theme.name.asc())
        ).all()
        for cid, theme_name in theme_rows:
            themes_by_id[cid].append(theme_name)

    items = [
        ComplaintSummary(
            complaint_id=row.complaint_id,
            date_received=row.date_received,
            product=row.product,
            sub_product=row.sub_product,
            issue=row.issue,
            sub_issue=row.sub_issue,
            company=row.company,
            state=row.state,
            zip_code=row.zip_code,
            submitted_via=row.submitted_via,
            company_response=row.company_response,
            timely_response=row.timely_response,
            narrative_preview=make_narrative_preview(row.narrative),
            themes=themes_by_id.get(row.complaint_id, []),
        )
        for row in rows
    ]

    return ComplaintListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_complaint_detail(db: Session, complaint_id: str) -> ComplaintDetail | None:
    """Fetch full complaint details, theme tags, and linked response-plan statuses."""
    row = db.execute(
        select(*_SUMMARY_COLUMNS).where(Complaint.complaint_id == complaint_id)
    ).first()
    if row is None:
        return None

    theme_rows = db.execute(
        select(Theme.name, ComplaintTheme.method, ComplaintTheme.confidence)
        .join(Theme, Theme.id == ComplaintTheme.theme_id)
        .where(ComplaintTheme.complaint_id == complaint_id)
        .order_by(ComplaintTheme.confidence.desc(), Theme.name.asc())
    ).all()

    plan_rows = db.execute(
        select(
            ResponsePlan.id,
            ResponsePlan.status,
            ResponsePlan.created_at,
            ResponsePlan.decided_at,
        )
        .where(ResponsePlan.complaint_id == complaint_id)
        .order_by(ResponsePlan.created_at.desc(), ResponsePlan.id.desc())
    ).all()

    return ComplaintDetail(
        complaint_id=row.complaint_id,
        date_received=row.date_received,
        product=row.product,
        sub_product=row.sub_product,
        issue=row.issue,
        sub_issue=row.sub_issue,
        narrative=row.narrative,
        company=row.company,
        state=row.state,
        zip_code=row.zip_code,
        submitted_via=row.submitted_via,
        company_response=row.company_response,
        timely_response=row.timely_response,
        themes=[
            ComplaintThemeDetail(name=name, method=method, confidence=float(confidence))
            for name, method, confidence in theme_rows
        ],
        response_plans=[
            ResponsePlanBrief(
                id=plan_id,
                status=plan_status,
                created_at=created_at,
                decided_at=decided_at,
            )
            for plan_id, plan_status, created_at, decided_at in plan_rows
        ],
    )
