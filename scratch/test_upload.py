import httpx

with open("data/dummy.pdf", "wb") as f:
    f.write(b"dummy pdf content")

response = httpx.post(
    "http://localhost:8000/api/v1/documents/upload",
    data={"workspace_id": "test_ws", "company_id": "test_co"},
    files={"file": ("dummy.pdf", open("data/dummy.pdf", "rb"), "application/pdf")}
)
print("Upload status:", response.status_code)
print("Upload response:", response.json())
