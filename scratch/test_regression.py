import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from ingestion.file_router import FileRouter

def run_regression():
    router = FileRouter()
    base_dir = Path(os.getcwd())
    manifest_path = base_dir / "data" / "manifests" / "v1_dataset_manifest.json"
    
    with open(manifest_path, 'r') as f:
        manifest = json.load(f)
        
    results = {
        "documents_attempted": 0,
        "documents_successfully_parsed": 0,
        "documents_failed": 0,
        "total_evidence_objects": 0,
        "errors": []
    }
    
    print("=" * 50)
    print("REGRESSION TEST: 13-DOCUMENT DATASET VIA ROUTER")
    print("=" * 50)
    
    for item in manifest:
        results["documents_attempted"] += 1
        rel_path = item.get("relative_path", "").replace("\\\\", "/")
        full_path = base_dir / rel_path
        
        try:
            evidence_list = router.ingest_file(
                file_path=str(full_path),
                company_id=item["company_id"],
                document_id=item["document_id"]
            )
            results["documents_successfully_parsed"] += 1
            results["total_evidence_objects"] += len(evidence_list)
            print(f"PASS: {item['filename']} -> {len(evidence_list)} evidence objects")
        except Exception as e:
            results["documents_failed"] += 1
            results["errors"].append({"document": item["filename"], "error": str(e)})
            print(f"FAIL: {item['filename']} -> {e}")
            
    print("\nRegression Results:")
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    run_regression()
