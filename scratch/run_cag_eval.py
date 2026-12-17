"""API CAG prefix-cache traces; never overwrites historical RAG evaluations."""
import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'finance-rag'))
from dotenv import load_dotenv
load_dotenv(ROOT / '.env')
load_dotenv(ROOT / 'finance-rag' / '.env')
from orchestration.cag import CAGUnavailable
from orchestration.cag_api import GroqCAGEngine
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.validator import EvidenceValidator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true', help='Real API prefix-cache test on synthetic evidence, not benchmark data.')
    parser.add_argument('--document', action='append', help='Exact indexed filename; repeat for multiple documents.')
    parser.add_argument('--all-documents', action='store_true', help='Use the entire scoped corpus; fail if it cannot fit.')
    parser.add_argument('--question')
    parser.add_argument('--repeat', type=int, default=2, help='Repeated API requests; cache hits must be reported by the provider.')
    parser.add_argument('--require-cache-hit', action='store_true', help='Fail verification if no provider-confirmed cache reuse is reported.')
    parser.add_argument('--workspace', default='workspace_default')
    parser.add_argument('--company', default='microsoft')
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error('--repeat must be positive')
    ids = None
    if args.smoke:
        from types import SimpleNamespace
        records = [{'document_id': 'synthetic_kv_test', 'source_file': 'synthetic_fixture.txt',
                    'evidence_id': 'ev_cag_fixture', 'element_type': 'text', 'page': 1,
                    'content': 'Synthetic Test Company: FY26 Q1 revenue was $10 billion. '
                               'FY26 Q2 revenue was $12 billion.\n' + '\n'.join(
                                   f'Synthetic glossary entry {i}: Financial statements describe reporting periods, '
                                   'revenue, costs, cash flows and accounting policies. This glossary does not add any financial values.'
                                   for i in range(40))}]
        db = SimpleNamespace(get_cag_evidence=lambda *args: records)
        questions = ['What was Synthetic Test Company revenue in FY26 Q1?',
                     'What was Synthetic Test Company revenue in FY26 Q2?']
    else:
        if not args.question or (not args.document and not args.all_documents):
            parser.error('Supply --question and either --document FILE or --all-documents.')
        if args.document and args.all_documents:
            parser.error('Choose --document or --all-documents, not both.')
        from storage.postgres import PostgresStorage
        db = PostgresStorage()
        if args.document:
            documents = db.find_documents_by_filenames(args.workspace, args.company, args.document)
            found = {d['source_file'].lower() for d in documents}
            if any(name.lower() not in found for name in args.document):
                parser.error('At least one requested file is not indexed in this workspace/company.')
            ids = [d['document_id'] for d in documents]
        questions = [args.question] * args.repeat
    engine = GroqCAGEngine(db)
    traces = []
    for number, question in enumerate(questions, 1):
        analysis = QueryAnalyzer().analyze(question)
        if ids is not None:
            analysis['document_ids'] = ids
        print(f'API CAG {number}/{len(questions)}: {question}', flush=True)
        try:
            result = engine.answer(question, args.workspace, args.company, analysis)
            result['validation'] = EvidenceValidator().validate(
                question, result['answer'], result['context'], result['sources'], analysis=analysis)
            result['question'] = question
            print(json.dumps({'answer': result['answer'], 'cag': result['cag'],
                              'validation': result['validation']}, ensure_ascii=True), flush=True)
        except CAGUnavailable as exc:
            result = {'question': question, 'error': str(exc), 'mode': 'cag', 'fallback_used': False}
            print(str(exc), flush=True)
        traces.append(result)
    folder = ROOT / 'eval_artifacts' / 'raw' / 'cag_api'
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target = folder / f'{"synthetic_smoke" if args.smoke else "scoped_eval"}_{stamp}.json'
    cache_verified = any(t.get('cag', {}).get('kv_cache_hit') is True for t in traces)
    with target.open('x', encoding='utf-8') as handle:
        json.dump({'synthetic_smoke': args.smoke, 'retrieval_used': False,
                   'provider_cache_reuse_verified': cache_verified,
                   'traces': traces}, handle, indent=2, default=str)
    print('Saved:', target, flush=True)
    if any(t.get('error') or t.get('validation', {}).get('status') != 'PASS' for t in traces):
        raise SystemExit(1)
    if args.smoke:
        assert '$10' in traces[0]['answer'] and '$12' in traces[1]['answer'], 'Wrong fixture values'
    print('Provider-confirmed cache hit:', cache_verified, flush=True)
    if args.require_cache_hit and not cache_verified:
        raise SystemExit('Answers completed, but provider KV reuse was not verified.')


if __name__ == '__main__':
    main()
