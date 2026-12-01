
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_current_user
from backend.app.db.session import get_db
from backend.app.models.ai_query import AIQuery
from backend.app.models.document import Document
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.user import User


router = APIRouter(
    prefix="/tenants/{tenant_id}/stats",
    tags=["Dashboard Statistics"],
)


@router.get("/")
def get_dashboard_stats(
    tenant_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return tenant-scoped dashboard statistics."""

    if current_user.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )

    total_documents = (
        db.query(func.count(Document.id))
        .filter(Document.tenant_id == tenant_id)
        .scalar()
        or 0
    )

    total_chunks = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.tenant_id == tenant_id)
        .scalar()
        or 0
    )

    total_team_members = (
        db.query(func.count(User.id))
        .filter(User.tenant_id == tenant_id)
        .scalar()
        or 0
    )

    total_ai_queries = (
        db.query(func.count(AIQuery.id))
        .filter(AIQuery.tenant_id == tenant_id)
        .scalar()
        or 0
    )

    return {
        "total_documents": total_documents,
        "total_chunks": total_chunks,
        "total_team_members": total_team_members,
        "ai_queries": total_ai_queries,
        "ai_queries_tracking_enabled": True,
    }
