"""Complaint explorer and detail endpoints: GET /complaints, GET /complaints/{id} (T005)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.read import ComplaintDetail, ComplaintListResponse
from app.services.complaints_service import (
    ComplaintFilters,
    get_complaint_detail,
    list_complaints,
)

router = APIRouter(prefix="/complaints", tags=["complaints"])


@router.get("", response_model=ComplaintListResponse)
def read_complaints(
    product: str | None = Query(default=None),
    issue: str | None = Query(default=None),
    state: str | None = Query(default=None),
    theme: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ComplaintListResponse:
    """Return one deterministic, filtered page of complaint summaries."""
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
        q=q,
        date_from=date_from,
        date_to=date_to,
    )
    return list_complaints(db, filters, page=page, page_size=page_size)


@router.get("/{complaint_id}", response_model=ComplaintDetail)
def read_complaint_detail(
    complaint_id: str,
    _user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> ComplaintDetail:
    """Return full details for one complaint, or 404 if not found."""
    detail = get_complaint_detail(db, complaint_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Complaint '{complaint_id}' not found.",
        )
    return detail
