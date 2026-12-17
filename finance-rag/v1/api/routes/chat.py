from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from v1.schemas.chat import ChatRequest, ChatResponse
from v1.services.chat_service import ChatService
from v1.schemas.common import ErrorResponse, APIError

router = APIRouter()

def get_chat_service() -> ChatService:
    return ChatService()

@router.post("", response_model=ChatResponse, responses={500: {"model": ErrorResponse}})
async def chat_endpoint(req: ChatRequest, service: ChatService = Depends(get_chat_service)):
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
        
    try:
        response = service.process_chat(req)
        return response
    except Exception as e:
        err = ErrorResponse(error=APIError(code="CHAT_FAILED", message=str(e)))
        raise HTTPException(status_code=500, detail=err.model_dump())

@router.post("/stream")
async def chat_stream_endpoint(req: ChatRequest, service: ChatService = Depends(get_chat_service)):
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
        
    try:
        generator = service.process_chat_stream(req)
        return StreamingResponse(
            generator,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    except Exception as e:
        err = ErrorResponse(error=APIError(code="CHAT_STREAM_FAILED", message=str(e)))
        raise HTTPException(status_code=500, detail=err.model_dump())
