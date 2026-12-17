"""Initialize and verify the native PostgresStore using existing source records.

No model calls. Existing facts are migrated only after current-source verification.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'finance-rag'))
from dotenv import load_dotenv
load_dotenv(ROOT / '.env')
from storage.postgres import PostgresStorage
from orchestration.company_memory import CompanyMemory
from orchestration.long_term_store import FinancialLongTermStore


def main():
    db = PostgresStorage()
    memory = FinancialLongTermStore(db.db_url)
    native = memory.get_store()
    if native is None:
        raise RuntimeError('Native PostgresStore initialization failed')
    ws, co = 'workspace_default', 'microsoft'
    memory.sync_documents(db, ws, co, force=True)
    documents = list(memory._values(memory.namespace(ws, co, 'documents')))
    verifier = CompanyMemory(db)
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM company_memory WHERE workspace_id=%s AND company_id=%s', (ws, co))
            facts = cur.fetchall()
    admitted, rejected = 0, []
    for row in facts:
        record = dict(row)
        receipt = verifier.check_reuse(ws, co, record)
        if receipt['accepted']:
            for key in ('metadata', 'source_hashes', 'source_evidence_ids', 'source_document_ids'):
                if isinstance(record.get(key), str):
                    record[key] = json.loads(record[key])
            # Select JSON-compatible fields; timestamps remain in the source table.
            record = {k: record.get(k) for k in ('memory_id', 'memory_type', 'metric', 'period', 'value',
                'source_evidence_ids', 'source_document_ids', 'source_hashes', 'metadata')}
            memory.remember_fact(ws, co, record)
            admitted += 1
        else:
            rejected.append(receipt['reason'])
    memory.close()

    # New instance and new pool must read data written by the first instance.
    reopened = FinancialLongTermStore(db.db_url)
    persisted = list(reopened._values(reopened.namespace(ws, co, 'documents')))
    assert {d['document_id'] for d in persisted} == {d['document_id'] for d in documents}
    found = reopened.find_documents(db, ws, co, 'Compare revenue in FY25 Q4 and FY26 Q4')
    periods = {p for d in found for p in d['periods']}
    assert {'FY25Q4', 'FY26Q4'}.issubset(periods), periods
    assert not list(reopened._values(reopened.namespace('isolated_verification', co, 'documents')))
    report = {'backend': 'langgraph.store.postgres.PostgresStore', 'documents_backfilled': len(documents),
        'facts_admitted': admitted, 'facts_rejected': rejected, 'reopened_connection_persistence': True,
        'cross_chat_comparison_document_ids': [d['document_id'] for d in found],
        'namespace_isolation': True, 'llm_calls': 0}
    reopened.close()
    target = ROOT / 'outputs' / 'langgraph_long_term_memory_verification.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
