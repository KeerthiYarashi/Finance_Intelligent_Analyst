"""Freeze the official public FinanceBench references; no LLM calls or PDF downloads.

This imports external gold answers but does not invent per-fact annotations or
declare our future model outputs human-reviewed.
"""
import datetime
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    'questions.jsonl': 'https://raw.githubusercontent.com/patronus-ai/financebench/main/data/financebench_open_source.jsonl',
    'documents.jsonl': 'https://raw.githubusercontent.com/patronus-ai/financebench/main/data/financebench_document_information.jsonl',
}


def main():
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'eval_artifacts/research_datasets' / f'financebench_{stamp}'
    out.mkdir(parents=True, exist_ok=False)
    provenance, data = {}, {}
    for name, url in SOURCES.items():
        request = urllib.request.Request(url, headers={'User-Agent': 'FinanceIntelligentAnalyst-Research/1.0'})
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
            provenance[name] = {'url': url, 'sha256': hashlib.sha256(payload).hexdigest(),
                                'etag': response.headers.get('ETag')}
        rows = [json.loads(line) for line in payload.decode('utf-8').splitlines() if line.strip()]
        data[name] = rows
        (out / name).write_bytes(payload)
    questions = data['questions.jsonl']
    if len(questions) != 150:
        raise ValueError('Official sample size changed; inspect the saved source snapshot')
    items = []
    for question in questions:
        items.append({'id': str(question['financebench_id']), 'question': question['question'],
                      'reference_answer': question['answer'], 'answerable': True,
                      'reference_document': question['doc_name'],
                      'reference_evidence': question.get('evidence', []),
                      'reference_provenance': 'FinanceBench authors expert-annotated public sample',
                      'required_facts': [], 'reviewed_by': None,
                      'annotation_status': 'needs_local_evidence_mapping_and_fact_decomposition'})
    benchmark = {'name': 'FinanceBench public sample — imported references',
                 'review_status': 'external_expert_gold_local_fact_annotations_pending',
                 'split': 'public_benchmark_do_not_tune_on_results', 'items': items}
    (out / 'review_package.json').write_text(json.dumps(benchmark, indent=2), encoding='utf-8')
    manifest = {'source_repository': 'https://github.com/patronus-ai/financebench',
                'sources': provenance, 'questions': len(questions),
                'question_documents': len({q['doc_name'] for q in questions}),
                'available_document_metadata': len(data['documents.jsonl']),
                'full_corpus_downloaded': False, 'new_llm_results': False,
                'note': 'Reference documents alone form a reduced-corpus task; preserve distractor access when comparing published shared-corpus baselines.'}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2))
    print(out)


if __name__ == '__main__':
    main()
