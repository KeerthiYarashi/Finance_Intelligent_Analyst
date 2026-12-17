import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from storage.postgres import PostgresStorage

def fetch_samples():
    db = PostgresStorage()
    # Let's fetch 10 random chunks from the microsoft company to use as ground truth
    query = """
    SELECT chunk_id, evidence_ids, document_id, content 
    FROM retrieval_chunks 
    WHERE company_id = 'microsoft' 
    LIMIT 20;
    """
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            
    samples = []
    for row in rows:
        samples.append({
            "chunk_id": row["chunk_id"],
            "evidence_ids": row["evidence_ids"],
            "document_id": row["document_id"],
            "content": row["content"]
        })
        
    print(json.dumps(samples, indent=2))

if __name__ == "__main__":
    fetch_samples()
