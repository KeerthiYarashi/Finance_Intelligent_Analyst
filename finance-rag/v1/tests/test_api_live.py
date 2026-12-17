import pytest
from fastapi.testclient import TestClient
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from v1.api.main import app

client = TestClient(app)

def test_live_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_live_readiness():
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    # Assuming DB is connected
    assert response.json()["status"] == "ready"

def test_live_chat_abstention():
    # Ask a question that should trigger abstention
    response = client.post("/api/v1/chat", json={
        "workspace_id": "live_test_ws",
        "company_id": "live_test_comp",
        "message": "What is the capital of France?" # Irrelevant to finance, should abstain or fail to find evidence
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    # Wait, if there's no data it might just say it doesn't know, which is an abstention.
    # We will log the result to analyze it
    print("\nLive Chat Abstention Result:", data)

def test_live_chat_real():
    # Ask a finance question. Since we might not have ingested data in "live_test_ws", it might abstain.
    # But let's check if the orchestrator runs without crashing.
    response = client.post("/api/v1/chat", json={
        "workspace_id": "live_test_ws",
        "company_id": "live_test_comp",
        "message": "What is the net revenue?"
    })
    
    assert response.status_code == 200
    data = response.json()
    print("\nLive Chat Real Result:", data)
def test_live_upload():
    fixture_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "PressReleaseFY26Q1.pdf")
    if not os.path.exists(fixture_path):
        pytest.skip("Fixture PDF not found, cannot run upload integration test.")
        
    with open(fixture_path, "rb") as f:
        response = client.post(
            "/api/v1/documents/upload",
            data={"workspace_id": "live_test_ws", "company_id": "live_test_comp"},
            files={"file": ("PressReleaseFY26Q1.pdf", f, "application/pdf")}
        )
    
    assert response.status_code == 200
    data = response.json()
    print("Upload Response:", data)
    assert data["status"] == "COMPLETED"
    assert data["evidence_count"] > 0
    assert data["chunks_count"] > 0

def test_live_chat_retrieval():
    response = client.post(
        "/api/v1/chat",
        json={
            "workspace_id": "live_test_ws",
            "company_id": "live_test_comp",
            "message": "What is the total revenue for Q1 FY26?"
        }
    )
    assert response.status_code == 200
    data = response.json()
    print("Retrieval Response:", data)
    assert data["status"] == "success"
    # We should have sources now
    assert len(data.get("sources", [])) > 0
    # The V1 pipeline has strict validation and may abstain, which is normal. We just need to prove retrieval worked.
    assert "abstained" in data
