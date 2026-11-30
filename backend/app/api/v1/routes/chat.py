
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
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
    db: Session = Depends(get_db),
):
    try:
        result = answer_question(
            db=db,
            query=request.query,
            tenant_id=tenant_id,
            limit=request.limit,
        )

        return ChatResponse(**result)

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
        logger.exception("Chat request failed for tenant %s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process the chat request.",
        ) from exc
