"""Trends aggregation endpoint: GET /trends (T005)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.read import TrendsResponse
from app.services.complaints_service import ComplaintFilters, get_trends

router = APIRouter(prefix="/trends", tags=["trends"])


@router.get("", response_model=TrendsResponse)
def read_trends(
    product: str | None = Query(default=None),
    issue: str | None = Query(default=None),
    state: str | None = Query(default=None),
    theme: str | None = Query(default=None),
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    top_issues: int = Query(default=20, ge=1, le=100),
    _user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> TrendsResponse:
    """Return complaint counts grouped by product, issue, state, month, and top-1 theme."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="date_from must be on or before date_to.",
        )

    filters = ComplaintFilters(
        product=product,
        issue=issue,
        state=state,
        theme=theme,
        date_from=date_from,
        date_to=date_to,
    )
    return get_trends(db, filters, top_issues=top_issues)
