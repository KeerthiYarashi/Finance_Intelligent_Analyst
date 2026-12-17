from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any

from v1.adapters.storage_adapter import get_storage

router = APIRouter()

class HealthResponse(BaseModel):
    status: str
    version: str

@router.get("/health", response_model=HealthResponse)
async def get_health():
    return HealthResponse(status="ok", version="v1.0.0")

@router.get("/health/ready")
async def get_readiness():
    try:
        storage = get_storage()
        # Verify db connection using count_documents
        doc_count = storage.count_documents()
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return {"status": "not_ready", "database": "disconnected", "error": "Database unavailable"}
