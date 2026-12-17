"""Preview or append conservative source-prose facts, preserving graph snapshots."""
import argparse
from collections import Counter
import datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'finance-rag'))
from graph.source_fact_backfill import extract_source_fact, attach_period_context, backfill, digest, POLICY


def snapshot(client):
    with client.driver.session() as session:
        nodes = session.run('MATCH (n) RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS properties ORDER BY id').data()
        edges = session.run('MATCH (a)-[r]->(b) RETURN elementId(r) AS id, elementId(a) AS start, elementId(b) AS end, type(r) AS type, properties(r) AS properties ORDER BY id').data()
    return dict(nodes=nodes, relationships=edges)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    load_dotenv(ROOT/'finance-rag/.env')
    from storage.postgres import PostgresStorage
    from graph.neo4j_client import Neo4jClient
    db, client = PostgresStorage(), Neo4jClient()
    if not client.is_available():
        raise RuntimeError('Neo4j unavailable; no graph writes attempted')
    # Exact joins enforce company/workspace scope, not only document ID.
    with db.get_connection() as connection:
        records = connection.execute('''SELECT e.evidence_id,e.document_id,e.workspace_id,
            e.company_id,e.content,e.element_type,e.page,e.source_bbox,d.source_file
            FROM evidence e JOIN documents d ON e.document_id=d.document_id
              AND e.workspace_id=d.workspace_id AND e.company_id=d.company_id
            WHERE e.workspace_id=%s AND e.company_id=%s AND length(trim(e.content))>0
            ORDER BY e.document_id,e.evidence_id''', ('workspace_default','microsoft')).fetchall()
    accepted, skipped = [], Counter()
    for record in attach_period_context(records):
        rows, reason = extract_source_fact(record)
        accepted.extend(rows)
        if reason:
            skipped[reason] += 1
    out = ROOT/'eval_artifacts/raw/source_graph_backfill'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True, exist_ok=False)
    before = snapshot(client)
    (out/'before_graph.json').write_text(json.dumps(before,indent=2,default=str),encoding='utf-8')
    (out/'candidate_receipts.json').write_text(json.dumps(accepted,indent=2),encoding='utf-8')
    report = dict(policy=POLICY, applied=False, raw_evidence_count=len(records),
                  source_documents=sorted({r['document_id'] for r in records}),
                  candidate_facts=len(accepted), skipped=dict(skipped),
                  candidates_by_document=dict(Counter(r['document_id'] for r in accepted)),
                  before_graph_sha256=digest(before), no_llm_api_calls=True)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if args.apply:
        # Verify PostgreSQL source content again immediately before committing.
        with db.get_connection() as connection:
            for row in accepted:
                current = connection.execute('''SELECT content FROM evidence WHERE evidence_id=%s
                    AND document_id=%s AND workspace_id=%s AND company_id=%s''',
                    (row['evidence_id'],row['document_id'],row['workspace_id'],row['company_id'])).fetchone()
                if not current or current['content'].strip() != row['quote']:
                    raise RuntimeError('Source changed since preview; graph not written')
                context = connection.execute('''SELECT content FROM evidence WHERE evidence_id=%s
                    AND document_id=%s AND workspace_id=%s AND company_id=%s''',
                    (row['period_source_evidence_id'],row['document_id'],row['workspace_id'],row['company_id'])).fetchone()
                if not context or context['content'] != row['period_source_quote']:
                    raise RuntimeError('Period heading changed since preview; graph not written')
        with client.driver.session() as session:
            report['matched_facts'] = backfill(session, accepted)
        after = snapshot(client)
        for key in ('nodes','relationships'):
            remaining={r['id']:r for r in after[key]}
            if any(remaining.get(r['id']) != r for r in before[key]):
                raise RuntimeError('Existing graph content changed; review saved snapshots')
        report.update(applied=True, existing_graph_unchanged=True,
                      added_nodes=len(after['nodes'])-len(before['nodes']),
                      added_relationships=len(after['relationships'])-len(before['relationships']))
        with client.driver.session() as session:
            report['idempotence_check_matched'] = backfill(session, accepted)
        if snapshot(client) != after:
            raise RuntimeError('Repeated append changed graph; inspect saved receipts')
        report['idempotent_replay_verified'] = True
        (out/'after_graph.json').write_text(json.dumps(after,indent=2,default=str),encoding='utf-8')
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    client.close()
    print(json.dumps(report,indent=2),flush=True)
    print('Saved:',out,flush=True)


if __name__ == '__main__':
    main()
