"""Discover available evidence in the database for benchmark creation."""
import os, sys, json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'finance-rag')))
from storage.postgres import PostgresStorage

db = PostgresStorage()
output_data = {}

with db.get_connection() as conn:
    with conn.cursor() as cur:
        # 1. Available documents
        cur.execute("SELECT DISTINCT document_id FROM retrieval_chunks WHERE workspace_id='workspace_default' AND company_id='microsoft';")
        output_data['documents'] = sorted([r['document_id'] for r in cur.fetchall()])
        
        # 2. Evidence count per document
        cur.execute("SELECT document_id, COUNT(*) as cnt FROM evidence GROUP BY document_id ORDER BY document_id;")
        output_data['evidence_counts'] = {r['document_id']: r['cnt'] for r in cur.fetchall()}
        
        # 3. Sample evidence
        target_docs = [
            'msft_fy26_q2_investor',
            'msft_fy26_q1_investor', 
            'msft_fy26_q3_investor',
            'msft_fy26_q4_investor',
            'msft_fy25_q2_earnings',
            'msft_fy25_annual_annual',
        ]
        
        output_data['samples'] = {}
        for doc_id in target_docs:
            if doc_id not in output_data['documents']:
                continue
            cur.execute("""
                SELECT evidence_id, element_type, content 
                FROM evidence 
                WHERE document_id = %s 
                ORDER BY evidence_id
                LIMIT 40;
            """, (doc_id,))
            output_data['samples'][doc_id] = [
                {'id': r['evidence_id'], 'type': r['element_type'], 'content': str(r['content'])[:150].replace('\n', ' ')}
                for r in cur.fetchall()
            ]

with open(os.path.join(os.path.dirname(__file__), 'discovery_output.json'), 'w', encoding='utf-8') as f:
    json.dump(output_data, f, indent=2)

