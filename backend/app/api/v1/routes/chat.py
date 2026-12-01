
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_current_user
from backend.app.db.session import get_db
from backend.app.models.ai_query import AIQuery
from backend.app.models.document import Document
from backend.app.models.user import User
from backend.app.schemas.chat import ChatRequest, ChatResponse
from backend.app.services.llm_service import LLMServiceError
from backend.app.services.rag_service import answer_question


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/tenants/{tenant_id}/chat",
    tags=["Chat"],
)


@router.post(
    "/",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
)
def chat_endpoint(
    tenant_id: UUID,
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Prevent users from querying another organization's knowledge base.
    if current_user.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )

    try:
        # Validate that the selected document belongs to this tenant.
        if request.document_id is not None:
            document = db.scalar(
                select(Document).where(
                    Document.id == request.document_id,
                    Document.tenant_id == current_user.tenant_id,
                )
            )

            if document is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Document not found.",
                )

            if document.status != "completed":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The selected document is not ready for chat.",
                )

        # Generate the AI response using the existing RAG pipeline.
        result = answer_question(
            db=db,
            query=request.query,
            tenant_id=current_user.tenant_id,
            limit=request.limit,
            document_id=request.document_id,
        )

        # Record metadata only after a successful AI response.
        # The actual prompt and generated answer are never stored.
        try:
            query_record = AIQuery(
                tenant_id=current_user.tenant_id,
                user_id=current_user.id,
            )

            db.add(query_record)
            db.commit()

        except SQLAlchemyError:
            db.rollback()
            logger.exception(
                "Failed to record AI query for tenant %s",
                tenant_id,
            )

        return ChatResponse(**result)

    except HTTPException:
        raise

    except LLMServiceError as exc:
        logger.exception("LLM service failed for tenant %s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is temporarily unavailable.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        db.rollback()
        logger.exception("Chat request failed for tenant %s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process the chat request.",
        ) from exc
