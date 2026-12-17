import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from v1.api.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

@patch('v1.api.routes.health.get_storage')
def test_readiness_ok(mock_get_storage):
    mock_storage = MagicMock()
    mock_storage.count_documents.return_value = 5
    mock_get_storage.return_value = mock_storage
    
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"

@patch('v1.api.routes.health.get_storage')
def test_readiness_fail(mock_get_storage):
    mock_storage = MagicMock()
    mock_storage.count_documents.side_effect = Exception("DB error")
    mock_get_storage.return_value = mock_storage
    
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "not_ready"

def test_chat_validation_empty_message():
    response = client.post("/api/v1/chat", json={
        "workspace_id": "ws1",
        "company_id": "comp1",
        "message": "   "
    })
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()

def test_chat_validation_missing_fields():
    response = client.post("/api/v1/chat", json={
        "message": "hello"
    })
    assert response.status_code == 422 # Pydantic validation error

@patch('v1.services.chat_service.get_orchestrator')
def test_chat_success(mock_get_orchestrator):
    mock_orch = MagicMock()
    mock_orch.process_query.return_value = {
        "answer": "This is the answer.",
        "conversation_id": "conv1",
        "message_id": "msg1",
        "validation": {"status": "PASS"},
        "abstained": False,
        "sources": [{
            "evidence_ids": ["ev1"],
            "document_id": "doc1",
            "metadata": {"source_filename": "report.pdf"},
            "page_start": 5,
            "section": "MD&A",
            "chunk_type": "text",
            "content": "some text",
            "rank": 1
        }],
        "calculation": {"type": "math", "result": 42}
    }
    mock_get_orchestrator.return_value = mock_orch
    
    response = client.post("/api/v1/chat", json={
        "workspace_id": "ws1",
        "company_id": "comp1",
        "message": "What is the revenue?"
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["answer"] == "This is the answer."
    assert data["validation_status"] == "PASS"
    assert data["abstained"] is False
    assert len(data["sources"]) == 1
    assert data["sources"][0]["evidence_id"] == "ev1"
    assert data["calculations"]["result"] == 42

@patch('v1.services.chat_service.get_orchestrator')
def test_chat_abstention(mock_get_orchestrator):
    mock_orch = MagicMock()
    mock_orch.process_query.return_value = {
        "answer": "I don't know.",
        "abstained": True,
        "abstention": {"reason": "INSUFFICIENT_EVIDENCE"},
        "validation": {"status": "NOT_APPLICABLE"}
    }
    mock_get_orchestrator.return_value = mock_orch
    
    response = client.post("/api/v1/chat", json={
        "workspace_id": "ws1",
        "company_id": "comp1",
        "message": "Unknown thing?"
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["abstained"] is True
    assert data["abstention_reason"] == "INSUFFICIENT_EVIDENCE"

@patch('v1.services.chat_service.get_orchestrator')
def test_chat_error(mock_get_orchestrator):
    mock_orch = MagicMock()
    mock_orch.process_query.side_effect = Exception("LLM Error")
    mock_get_orchestrator.return_value = mock_orch
    
    response = client.post("/api/v1/chat", json={
        "workspace_id": "ws1",
        "company_id": "comp1",
        "message": "Break things"
    })
    
    assert response.status_code == 500
    assert "LLM Error" in response.json()["detail"]["error"]["message"]

def test_document_upload_unsupported():
    response = client.post("/api/v1/documents/upload", 
        data={"workspace_id": "ws1", "company_id": "comp1"},
        files={"file": ("test.txt", b"dummy content", "text/plain")}
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "UNSUPPORTED_FILE"

@patch('v1.services.document_service.get_storage')
@patch('v1.services.document_service.FileRouter')
def test_document_upload_success(mock_router, mock_storage):
    mock_storage_instance = MagicMock()
    mock_storage.return_value = mock_storage_instance
    
    mock_router_instance = MagicMock()
    mock_router.return_value = mock_router_instance
    
    response = client.post("/api/v1/documents/upload", 
        data={"workspace_id": "ws1", "company_id": "comp1"},
        files={"file": ("report.pdf", b"dummy content", "application/pdf")}
    )
    
    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"
    assert response.json()["filename"] == "report.pdf"
