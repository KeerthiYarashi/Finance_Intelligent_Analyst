import os
import sys
import uuid
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder

def format_visual_evidence_for_retrieval(vev: dict) -> str:
    """
    Converts structured visual evidence into a text chunk suitable for embedding and retrieval.
    """
    lines = []
    lines.append(f"VISUAL FIGURE / CHART (Type: {vev.get('figure_type', 'unknown')})")
    if vev.get("title"):
        lines.append(f"Title: {vev['title']}")
    if vev.get("x_axis") and vev.get("y_axis"):
        lines.append(f"Axes: X={vev['x_axis']}, Y={vev['y_axis']}")
    if vev.get("units"):
        lines.append(f"Units: {vev['units']}")
        
    obs = vev.get("observations", [])
    if isinstance(obs, str):
        try: obs = json.loads(obs)
        except: obs = []
    if obs:
        lines.append("Observations:")
        for o in obs:
            lines.append(f"  - {o}")
            
    num = vev.get("numeric_values", [])
    if isinstance(num, str):
        try: num = json.loads(num)
        except: num = []
    if num:
        lines.append("Extracted Values:")
        for n in num:
            lines.append(f"  - {n}")
            
    unc = vev.get("uncertainties", [])
    if isinstance(unc, str):
        try: unc = json.loads(unc)
        except: unc = []
    if unc:
        lines.append("Uncertainties/Limitations:")
        for u in unc:
            lines.append(f"  - {u}")
            
    return "\n".join(lines)

def embed_visual_evidence(db: PostgresStorage, embedder: Embedder, workspace_id: str, company_id: str):
    """
    Fetches all visual evidence, formats them, generates embeddings, and saves them as retrieval_chunks.
    """
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM visual_evidence WHERE workspace_id = %s AND company_id = %s",
                (workspace_id, company_id)
            )
            visual_records = cur.fetchall()

    if not visual_records:
        print("No visual evidence found.")
        return

    print(f"Embedding {len(visual_records)} visual evidence records...")
    
    for vev in visual_records:
        text_rep = format_visual_evidence_for_retrieval(vev)
        embedding = embedder.embed_texts([text_rep])[0]
        
        chunk_id = f"chunk_vev_{vev['visual_evidence_id']}"
        evidence_ids = [vev["evidence_id"]]
        
        # Check if already exists to avoid duplicates
        with db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT chunk_id FROM retrieval_chunks WHERE chunk_id = %s", (chunk_id,))
                if cur.fetchone():
                    continue
        db.insert_chunk_batch([{
            "chunk_id": chunk_id,
            "document_id": vev["document_id"],
            "workspace_id": vev["workspace_id"],
            "company_id": vev["company_id"],
            "content": text_rep,
            "evidence_ids": evidence_ids,
            "page_start": None,
            "page_end": None,
            "section": "VISUAL_FIGURE",
            "chunk_type": "visual_evidence",
            "previous_chunk_id": None,
            "next_chunk_id": None,
            "metadata": {}
        }])
        
        db.update_chunk_embeddings([(chunk_id, embedding)])
        
    print("Done.")

if __name__ == "__main__":
    db = PostgresStorage()
    embedder = Embedder()
    embed_visual_evidence(db, embedder, "workspace_default", "microsoft")
