"""Pydantic v2 response schemas for trends, complaint list, and complaint detail (T003)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

NARRATIVE_PREVIEW_MAX_LEN = 240


def make_narrative_preview(narrative: str | None) -> str | None:
    """Return a clean short snippet (<= 240 chars) for list rows, or None if blank."""
    if narrative is None:
        return None
    cleaned = " ".join(narrative.split())
    if not cleaned:
        return None
    if len(cleaned) <= NARRATIVE_PREVIEW_MAX_LEN:
        return cleaned
    return f"{cleaned[: NARRATIVE_PREVIEW_MAX_LEN - 3].rstrip()}..."


class TrendBucket(BaseModel):
    """One labeled count bar used by dashboard charts."""

    label: str
    count: int


class FilterOptions(BaseModel):
    """Distinct filter choices to populate dashboard/explorer dropdowns."""

    products: list[str]
    states: list[str]
    themes: list[str]


class TrendsResponse(BaseModel):
    """Aggregated complaint counts matching Gold summary semantics [AC-03]."""

    total_complaints: int
    by_product: list[TrendBucket]
    by_issue: list[TrendBucket]
    by_state: list[TrendBucket]
    by_month: list[TrendBucket]
    by_theme: list[TrendBucket]
    available_filters: FilterOptions


class ComplaintThemeDetail(BaseModel):
    """One theme tag attached to a complaint with tagging metadata."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    method: str
    confidence: float


class ComplaintSummary(BaseModel):
    """Compact complaint row for paginated explorer results (never exposes embedding)."""

    complaint_id: str
    date_received: date
    product: str
    sub_product: str | None
    issue: str
    sub_issue: str | None
    company: str | None
    state: str | None
    zip_code: str | None
    submitted_via: str | None
    company_response: str | None
    timely_response: bool | None
    narrative_preview: str | None
    themes: list[str]


class ComplaintListResponse(BaseModel):
    """Paginated response envelope for GET /complaints."""

    items: list[ComplaintSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class ResponsePlanBrief(BaseModel):
    """Lightweight response-plan status shown inside complaint details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    created_at: datetime
    decided_at: datetime | None


class ComplaintDetail(BaseModel):
    """Full single-complaint payload (never exposes embedding)."""

    complaint_id: str
    date_received: date
    product: str
    sub_product: str | None
    issue: str
    sub_issue: str | None
    narrative: str | None
    company: str | None
    state: str | None
    zip_code: str | None
    submitted_via: str | None
    company_response: str | None
    timely_response: bool | None
    themes: list[ComplaintThemeDetail]
    response_plans: list[ResponsePlanBrief]
