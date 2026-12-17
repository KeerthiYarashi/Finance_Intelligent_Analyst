"""Check source receipts, retrieval reachability and PostgreSQL rehydration."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'finance-rag'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    args=parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    load_dotenv(ROOT/'finance-rag/.env')
    from storage.postgres import PostgresStorage
    from graph.neo4j_client import Neo4jClient
    from graph.graph_retriever import GraphRetriever
    rows=json.loads((args.run/'candidate_receipts.json').read_text())
    db,client=PostgresStorage(),Neo4jClient()
    if not client.is_available():
        raise RuntimeError('Graph unavailable')
    with client.driver.session() as session:
        stored=session.run('MATCH (f:SourceFinancialFact) WHERE f.id IN $ids RETURN properties(f) AS fact',
                           ids=[r['id'] for r in rows]).data()
    actual={r['fact']['id']:r['fact'] for r in stored}
    for row in rows:
        if actual.get(row['id']) != row:
            raise RuntimeError('Stored fact receipt mismatch')
    # Re-read both the actual value evidence and positioned period heading.
    ids=sorted({r['evidence_id'] for r in rows}|{r['period_source_evidence_id'] for r in rows})
    with db.get_connection() as connection:
        sources=connection.execute('''SELECT evidence_id,document_id,content FROM evidence
            WHERE workspace_id=%s AND company_id=%s AND evidence_id=ANY(%s)''',
            ('workspace_default','microsoft',ids)).fetchall()
    by_id={r['evidence_id']:r for r in sources}
    for row in rows:
        for id_key,quote_key in (('evidence_id','quote'),('period_source_evidence_id','period_source_quote')):
            source=by_id.get(row[id_key])
            if not source or source['document_id']!=row['document_id'] or source['content'].strip()!=row[quote_key].strip():
                raise RuntimeError('Source or period heading changed')
    value_ids=sorted({r['evidence_id'] for r in rows})
    chunks=db.get_chunks_by_evidence_ids('workspace_default','microsoft',value_ids)
    mapped={eid for c in chunks for eid in c['evidence_ids']}
    if not set(value_ids).issubset(mapped):
        raise RuntimeError('Graph evidence has no indexed chunk')
    retriever=GraphRetriever(client)
    checks=[]
    for metric,period in sorted({(r['metric'],r['period']) for r in rows}):
        expected={r['evidence_id'] for r in rows if r['metric']==metric and r['period']==period}
        candidates=retriever.retrieve('workspace_default','microsoft',f'What was {metric} in {period}?',{},20)
        observed={r['evidence_id'] for r in candidates}
        checks.append(dict(metric=metric,period=period,expected_evidence_ids=sorted(expected),
                           retrieved_evidence_ids=sorted(observed),all_expected_present=expected.issubset(observed)))
    report=dict(kind='source_receipt_and_retrieval_reachability_audit',graph_available=True,
                source_fact_receipts_verified=len(rows),source_evidence_ids_rehydrated=len(value_ids),
                indexed_chunks_rehydrated=len(chunks),metric_period_cases=len(checks),
                passed_cases=sum(r['all_expected_present'] for r in checks),checks=checks,
                independent_financial_accuracy_review=False,not_a_recall_mrr_benchmark=True)
    with (args.run/'graph_coverage_audit.json').open('x',encoding='utf-8') as output:
        json.dump(report,output,indent=2)
    client.close()
    print(json.dumps({k:v for k,v in report.items() if k!='checks'},indent=2))
    if report['passed_cases']!=len(checks):
        raise RuntimeError('Some source facts were not reached by production graph retrieval')


if __name__=='__main__':
    main()
