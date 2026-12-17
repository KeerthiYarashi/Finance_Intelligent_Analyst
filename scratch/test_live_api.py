import requests
import json

base_url = "http://127.0.0.1:8000"

# 1. Health
r_h = requests.get(f"{base_url}/api/v1/health")
print(f"HEALTH: {r_h.status_code} {r_h.json()}")

# 2. Readiness
r_r = requests.get(f"{base_url}/api/v1/health/ready")
print(f"READY: {r_r.status_code} {r_r.json()}")

# 3. Unsupported file upload (.txt)
files = {'file': ('test.txt', b'some text', 'text/plain')}
data = {'workspace_id': 'workspace_default', 'company_id': 'msft'}
r_up = requests.post(f"{base_url}/api/v1/documents/upload", files=files, data=data)
print(f"UNSUPPORTED_UPLOAD: {r_up.status_code} {r_up.text}")

# 4. Documents list
r_docs = requests.get(f"{base_url}/api/v1/documents?workspace_id=workspace_default&company_id=msft")
print(f"DOCUMENTS_LIST: {r_docs.status_code} count={len(r_docs.json())}")
