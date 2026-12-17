import sys
sys.path.append('finance-rag')

from storage.postgres import PostgresStorage
storage = PostgresStorage()
with storage.get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'documents';")
        cols = [r['column_name'] for r in cur.fetchall()]
        print('Columns in documents:', cols)
        
        cur.execute("SELECT document_id, source_file, metadata FROM documents WHERE workspace_id = 'workspace_default';")
        rows = cur.fetchall()
        print('Sample rows count:', len(rows))
        for r in rows:
            print('Doc Row:', dict(r))

        cur.execute("SELECT count(*), company_id, workspace_id FROM evidence GROUP BY company_id, workspace_id;")
        print('\nEvidence grouped by company_id, workspace_id:')
        for r in cur.fetchall():
            print(' ', dict(r))
