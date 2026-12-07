import logging

from fastapi import APIRouter, HTTPException

from app.schemas.generation import GenerateRequest, GenerateResponse
from app.services.ai import AIServiceError, create_draft

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    try:
        content = create_draft(request.summary)
    except AIServiceError as exc:
        # Keep the client message generic, but leave the real provider error in the server log.
        logger.warning("draft generation failed: %s", exc.__cause__ or exc)
        raise HTTPException(
            status_code=502,
            detail="The draft service is unavailable. Please try again.",
        ) from exc
    return GenerateResponse(content=content)