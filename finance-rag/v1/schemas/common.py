from pydantic import BaseModel
from typing import Optional, Any

class APIError(BaseModel):
    code: str
    message: str
    request_id: Optional[str] = None

class ErrorResponse(BaseModel):
    error: APIError
