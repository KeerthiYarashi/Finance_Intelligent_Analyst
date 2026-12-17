from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import List
from pathlib import Path
from ingestion.file_router import FileRouter

from v1.schemas.document import DocumentUploadResponse
from v1.services.document_service import DocumentService
from v1.schemas.common import ErrorResponse, APIError

router = APIRouter()

def get_document_service() -> DocumentService:
    return DocumentService()

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    workspace_id: str = Form(...),
    company_id: str = Form(...),
    file: UploadFile = File(...),
    service: DocumentService = Depends(get_document_service)
):
    if Path(file.filename or "").suffix.lower() not in FileRouter.SUPPORTED_EXTENSIONS:
        supported = ", ".join(FileRouter.SUPPORTED_EXTENSIONS)
        err = ErrorResponse(error=APIError(code="UNSUPPORTED_FILE", message=f"Supported formats: {supported}."))
        raise HTTPException(status_code=400, detail=err.model_dump())
        
    try:
        res = service.process_upload(file, workspace_id, company_id)
        return DocumentUploadResponse(**res)
    except Exception as e:
        err = ErrorResponse(error=APIError(code="UPLOAD_FAILED", message=str(e)))
        raise HTTPException(status_code=500, detail=err.model_dump())

@router.get("", response_model=List[dict])
@router.get("/", response_model=List[dict])
async def list_documents(
    workspace_id: str = None,
    company_id: str = None,
    service: DocumentService = Depends(get_document_service)
):
    try:
        return service.list_documents(workspace_id=workspace_id, company_id=company_id)
    except Exception as e:
        err = ErrorResponse(error=APIError(code="LIST_FAILED", message=str(e)))
        raise HTTPException(status_code=500, detail=err.model_dump())
