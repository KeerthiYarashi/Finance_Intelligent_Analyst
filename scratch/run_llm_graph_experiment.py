"""Build an isolated LLM graph, then optionally run the real 20-question evaluation."""
import argparse
import json
import os
import sys
import inspect
import time
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'finance-rag'))
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / '.env', override=True)
load_dotenv(ROOT / 'finance-rag/.env', override=False)

from graph.neo4j_client import Neo4jClient
from graph.llm_experiment import production_snapshot, digest, batches, extract_batch, write_facts
from storage.postgres import PostgresStorage
from orchestration.llm_gateway import LLMGateway


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--namespace', default='llm_graph_compact_v1')
    parser.add_argument('--evaluate', action='store_true')
    parser.add_argument('--max-batches', type=int, default=None)
    parser.add_argument('--request-interval', type=float, default=60.0,
                        help='Minimum seconds between extraction calls; accommodates low output-token quotas')
    args = parser.parse_args()
    if not __import__('re').fullmatch(r'[a-zA-Z0-9_-]{1,80}', args.namespace):
        raise ValueError('Invalid experiment namespace')
    folder = ROOT / 'eval_artifacts/graph_experiments' / args.namespace
    folder.mkdir(parents=True, exist_ok=True)
    client = Neo4jClient()
    if not client.is_available():
        raise RuntimeError('Neo4j unavailable; existing graph has not been changed')
    try:
        before = production_snapshot(client)
        backup = folder / ('production_snapshot_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '.json')
        with backup.open('x', encoding='utf-8') as out:
            json.dump(before, out, indent=2, default=str)
        print(f'Preserved {len(before["nodes"])} nodes and {len(before["relationships"])} relationships: {backup}', flush=True)
        manifest = json.loads((ROOT / 'data/manifests/v1_dataset_manifest.json').read_text())
        if len(manifest) != 13:
            raise RuntimeError('Expected the frozen 13-document corpus')
        import hashlib
        for doc in manifest:
            if hashlib.sha256((ROOT / doc['relative_path']).read_bytes()).hexdigest() != doc['sha256']:
                raise RuntimeError('Source PDF differs from corpus manifest')
        chunks = PostgresStorage().get_all_chunks('workspace_default', 'microsoft', [d['document_id'] for d in manifest])
        if {c['document_id'] for c in chunks} != {d['document_id'] for d in manifest}:
            raise RuntimeError('PostgreSQL chunks do not cover all 13 documents')
        gateway = LLMGateway()
        config = {'namespace': args.namespace, 'builder': 'schema_constrained_llm_compact_v1', 'max_chars': 16000,
                  'extractor_digest': digest(inspect.getsource(extract_batch)), 'max_facts_per_batch': 4, 'max_output_tokens': 900,
                  'corpus': manifest, 'chunks_digest': digest(sorted(chunks, key=lambda c: c['chunk_id'])), 'chunks': len(chunks),
                  'model': gateway.model, 'provider': gateway.provider, 'temperature': gateway.temperature}
        config_file = folder / 'build_config.json'
        if config_file.exists() and json.loads(config_file.read_text()) != config:
            raise RuntimeError('Source/config changed. Use a new namespace, not this checkpoint.')
        config_file.write_text(json.dumps(config, indent=2), encoding='utf-8')
        inputs = list(batches(chunks))
        done, accepted, attempted, error = 0, 0, 0, None
        last_request_at = None
        for index, batch in enumerate(inputs):
            checkpoint = folder / f'batch_{index:04d}_{digest(batch)[:12]}.json'
            try:
                if checkpoint.exists():
                    result = json.loads(checkpoint.read_text(encoding='utf-8'))
                else:
                    if args.max_batches is not None and attempted >= args.max_batches:
                        break
                    if last_request_at is not None:
                        delay = args.request_interval - (time.monotonic() - last_request_at)
                        if delay > 0:
                            print(f'Quota pacing: next extraction in {delay:.0f}s', flush=True)
                            while delay > 0:
                                pause = min(delay, 20)
                                time.sleep(pause)
                                delay -= pause
                    print(f'Extracting batch {index+1}/{len(inputs)} ({len(batch)} chunks)…', flush=True)
                    last_request_at = time.monotonic()
                    result = extract_batch(gateway, batch)
                    attempted += 1
                    checkpoint.write_text(json.dumps(result, indent=2), encoding='utf-8')
                write_facts(client, args.namespace, 'workspace_default', 'microsoft', result['accepted'])
                accepted += len(result['accepted'])
                done += 1
                (folder / 'build_status.json').write_text(json.dumps({
                    'complete': False, 'completed_batches': done, 'total_batches': len(inputs),
                    'accepted_facts': accepted, 'namespace': args.namespace,
                    'state': 'building', 'snapshot': str(backup),
                }, indent=2), encoding='utf-8')
            except Exception as exc:
                error = str(exc)
                print(f'Build paused at batch {index+1}: {error}', flush=True)
                break
        unchanged = digest(production_snapshot(client)) == digest(before)
        state = {'complete': done == len(inputs), 'completed_batches': done, 'total_batches': len(inputs),
                 'accepted_facts': accepted, 'production_unchanged': unchanged, 'error': error,
                 'snapshot': str(backup), 'namespace': args.namespace}
        (folder / 'build_status.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
        print(json.dumps(state, indent=2), flush=True)
        if not unchanged:
            raise RuntimeError('Production graph changed during experiment; investigate concurrent writes')
        if args.evaluate:
            if not state['complete']:
                raise RuntimeError('Full evaluation refused: build incomplete. Resume the same command later.')
            from eval_artifacts.run_eval import run_v1_evaluation
            run_v1_evaluation(runs=1, use_cross_encoder=False, use_graph=True,
                              graph_namespace=args.namespace, output_subdir='v1_' + args.namespace, resume=True)
            from eval_artifacts.compute_metrics_v3 import run_evaluation
            metrics = run_evaluation(str(ROOT / 'eval_artifacts/raw' / ('v1_' + args.namespace) / 'run_1'), str(ROOT / 'eval_artifacts/gold_facts.json'))
            (folder / 'evaluation_metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
            print(json.dumps({k:v for k,v in metrics.items() if k != 'per_query'}, indent=2))
    finally:
        client.close()


if __name__ == '__main__':
    main()
