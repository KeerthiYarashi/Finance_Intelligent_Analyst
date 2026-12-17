import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from ingestion.file_router import FileRouter

def get_base_dir():
    return Path(os.getcwd())

def test_supabase_storage():
    print("="*50)
    print("PHASE 6: SUPABASE POSTGRESQL + EVIDENCE STORAGE TEST")
    print("="*50)

    # TEST A - Database Connection
    print("\n[TEST A] Database Connection")
    try:
        storage = PostgresStorage()
        conn = storage.get_connection()
        conn.close()
        print("PASS: Connected to PostgreSQL successfully.")
    except Exception as e:
        print(f"FAIL: Database connection failed: {e}")
        return

    # TEST B - Schema Creation
    print("\n[TEST B] Schema Creation")
    try:
        schema_path = get_base_dir() / "finance-rag" / "storage" / "schema.sql"
        storage.init_schema(str(schema_path))
        print("PASS: Schema initialized successfully.")
    except Exception as e:
        print(f"FAIL: Schema creation failed: {e}")
        return

    # Phase 4/5 Parsing
    router = FileRouter()
    manifest_path = get_base_dir() / "data" / "manifests" / "v1_dataset_manifest.json"
    
    with open(manifest_path, 'r') as f:
        manifest = json.load(f)

    all_evidence_count = 0
    inserted_docs = 0
    inserted_ev = 0
    sample_ev = None

    print("\n[TEST C & D] Document & Evidence Insertion (Iterative)")
    for item in manifest:
        rel_path = item.get("relative_path", "").replace("\\\\", "/")
        full_path = get_base_dir() / rel_path
        
        doc_record = {
            "document_id": item["document_id"],
            "workspace_id": "workspace_default",
            "company_id": item["company_id"],
            "source_file": item["filename"],
            "source_type": "pdf",
            "source_hash": item.get("sha256", ""),
            "metadata": {"category": item.get("document_category", "")}
        }

        try:
            ev_list = router.ingest_file(
                file_path=str(full_path),
                company_id=item["company_id"],
                document_id=item["document_id"]
            )
            all_evidence_count += len(ev_list)
            
            if storage.insert_document(doc_record):
                inserted_docs += 1
                
            evidence_dicts = [ev.to_dict() for ev in ev_list]
            inserted_count = storage.insert_evidence_batch(evidence_dicts)
            inserted_ev += inserted_count
            
            print(f"  Parsed & Inserted: {item['filename']} -> {len(ev_list)} objects")
            
            if ev_list and not sample_ev:
                sample_ev = ev_list[0].to_dict()
                
        except Exception as e:
            print(f"  Error parsing/inserting {item['filename']}: {e}")

    db_doc_count = storage.count_documents()
    if db_doc_count == 13:
        print(f"PASS: {db_doc_count}/13 documents stored.")
    else:
        print(f"FAIL: Expected 13 documents, got {db_doc_count}")

    db_ev_count = storage.count_evidence()
    if db_ev_count == 2987:
        print(f"PASS: {db_ev_count}/2987 evidence objects stored.")
    else:
        print(f"FAIL: Expected 2987 evidence objects, got {db_ev_count}")

    # TEST E & F - Round-trip retrieval and Provenance Preservation
    print("\n[TEST E & F] Round-trip Retrieval & Provenance")
    try:
        if not sample_ev:
            print("FAIL: No sample evidence found to test.")
        else:
            retrieved_ev = storage.get_evidence(sample_ev["evidence_id"])
            
            if not retrieved_ev:
                print("FAIL: Could not retrieve inserted evidence.")
            else:
                orig_prov = sample_ev.get("provenance", {})
                retrieved_prov = retrieved_ev.get("provenance", {})
                
                if isinstance(retrieved_prov, str):
                    retrieved_prov = json.loads(retrieved_prov)
                    
                if orig_prov == retrieved_prov:
                    print("PASS: Provenance preserved structurally through round trip.")
                else:
                    print(f"FAIL: Provenance mismatch.\nOrig: {orig_prov}\nRetrieved: {retrieved_prov}")
    except Exception as e:
        print(f"FAIL: Round-trip error: {e}")

    # TEST G - Orphan Evidence
    print("\n[TEST G] Orphan Evidence Check")
    try:
        with storage.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute('''
                    SELECT COUNT(*) as orphan_count
                    FROM evidence e
                    LEFT JOIN documents d ON e.document_id = d.document_id
                    WHERE d.document_id IS NULL;
                ''')
                orphan_count = cur.fetchone()["orphan_count"]
                
        if orphan_count == 0:
            print("PASS: 0 orphan evidence objects found.")
        else:
            print(f"FAIL: Found {orphan_count} orphan evidence objects.")
    except Exception as e:
        print(f"FAIL: Orphan check error: {e}")

    # TEST H - Duplicate Evidence IDs Check
    print("\n[TEST H] Duplicate Evidence IDs Check")
    try:
        with storage.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute('''
                    SELECT evidence_id, COUNT(*) as c
                    FROM evidence
                    GROUP BY evidence_id
                    HAVING COUNT(*) > 1;
                ''')
                duplicates = cur.fetchall()
                
        if len(duplicates) == 0:
            print("PASS: 0 duplicate evidence IDs found.")
        else:
            print(f"FAIL: Found {len(duplicates)} duplicate evidence IDs.")
    except Exception as e:
        print(f"FAIL: Duplicate check error: {e}")

    # TEST I - Transaction Rollback
    print("\n[TEST I] Transaction Rollback Check")
    try:
        bad_evidence = [
            {
                "evidence_id": "bad_1", "document_id": "nonexistent_doc",
                "workspace_id": "test", "company_id": "test", "page_id": "test",
                "source_file": "test", "source_type": "pdf", "element_type": "text"
            },
            {
                "evidence_id": "bad_2", "document_id": "nonexistent_doc",
                "workspace_id": "test", "company_id": "test", "page_id": "test",
                "source_file": "test", "source_type": "pdf", "element_type": "text"
            }
        ]
        
        storage.insert_evidence_batch(bad_evidence)
        print("FAIL: Bad batch insertion did not raise an exception.")
    except Exception as e:
        bad_count = 0
        with storage.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as c FROM evidence WHERE evidence_id IN ('bad_1', 'bad_2');")
                bad_count = cur.fetchone()["c"]
        if bad_count == 0:
            print("PASS: Transaction correctly rolled back partial insertion.")
        else:
            print(f"FAIL: Transaction did not roll back! Found {bad_count} bad rows.")

    # TEST J - Phase 5 Regression (Checked implicitly by tests above)
    print("\n[TEST J] Phase 5 Regression")
    if db_ev_count >= 2987:
        print("PASS: The multi-format FileRouter correctly parsed the 13-document PDF dataset again.")
    else:
        print("FAIL: FileRouter failed to reproduce the 2,987 expected evidence objects.")

if __name__ == "__main__":
    test_supabase_storage()
