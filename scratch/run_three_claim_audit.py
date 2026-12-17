"""Source-grounded component ablations, not an end-to-end or held-out benchmark.

Runs production admission/validation/coverage functions against the frozen
13-document snapshot. Negative answers and source updates are controlled
mutations; no model call or persistent memory write is performed.
"""
import argparse
import copy
import datetime
from decimal import Decimal
import hashlib
import itertools
import json
import re
from pathlib import Path
from statistics import mean
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'finance-rag')]
from orchestration.company_memory import CompanyMemory
from orchestration.validator import EvidenceValidator
from orchestration.evidence_selection import ensure_comparison_coverage
from retrieval.bm25_retriever import BM25Retriever
from evaluation.research.metrics import evidence_ids


class SnapshotStorage:
    """Read-only adapter over actual saved chunks; no mock financial evidence."""
    def __init__(self, chunks):
        self.chunks = copy.deepcopy(chunks)

    def get_all_chunks(self, workspace_id, company_id, document_ids=None):
        return [copy.deepcopy(c) for c in self.chunks
                if c.get('workspace_id') == workspace_id and c.get('company_id') == company_id
                and (document_ids is None or c['document_id'] in document_ids)]

    def get_chunks_by_evidence_ids(self, workspace_id, company_id, ids):
        return [c for c in self.get_all_chunks(workspace_id, company_id)
                if set(c.get('evidence_ids', [])) & set(ids)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    args = parser.parse_args()
    frozen_path = args.study / 'frozen_corpus.json'
    frozen = json.loads(frozen_path.read_text())
    receipts_path = ROOT / 'eval_artifacts/raw/source_graph_backfill/20261018T204741825585Z/candidate_receipts.json'
    receipts = json.loads(receipts_path.read_text())
    db = SnapshotStorage(frozen['chunks'])
    ws, company = 'workspace_default', 'microsoft'
    memory_rows, stale_rows, validation_rows = [], [], []
    positive_errors = []
    for index, receipt in enumerate(receipts):
        matches = [c for c in frozen['chunks'] if receipt['evidence_id'] in c.get('evidence_ids', [])
                   and c['document_id'] == receipt['document_id']]
        if not matches:
            raise ValueError('Source receipt no longer rehydrates')
        source = copy.deepcopy(sorted(matches, key=lambda c: c['chunk_id'])[0])
        if receipt['quote'] not in source['content']:
            raise ValueError('Quote absent from source')
        value = Decimal(receipt['value'])
        per_share = receipt['unit'] == 'per_share'
        amount = value if per_share else value / Decimal(10**9)
        amount_text = format(amount, 'f').rstrip('0').rstrip('.') if '.' in format(amount, 'f') else str(amount)
        quantity = '$' + amount_text + ('' if per_share else ' billion')
        period = receipt['period']
        metric = receipt['metric']
        question = f'What was {metric} in {period}?'
        answer = f'{period} {metric} was {quantity}. [SOURCE 1]'
        base = dict(answer=answer, validation={'status': 'PASS'}, sources=[source], abstained=False, analysis={})
        wrong_period = period[:-1] + str(int(period[-1]) % 4 + 1)
        mutations = [('supported', True, answer),
                     ('wrong_period', False, answer.replace(period, wrong_period)),
                     ('wrong_currency', False, answer.replace('$', 'EUR ')),
                     ('wrong_value', False, answer.replace(quantity, '$' + str(amount * Decimal('1.19')) + ('' if per_share else ' billion')))]
        if not per_share:
            mutations += [('wrong_scale', False, answer.replace('billion', 'million')),
                          ('equivalent_scale', True, answer.replace(quantity, '$' + format(value / Decimal(10**6), 'f') + ' million'))]
        for kind, expected, candidate in mutations:
            result = {**base, 'answer': candidate}
            start = time.perf_counter()
            admission = CompanyMemory(db).check_admission(ws, company, question, result)
            elapsed = time.perf_counter() - start
            row = dict(case=f'{index:02d}_{kind}', kind=kind, expected_accept=expected,
                       source_document_id=source['document_id'], source_evidence_id=receipt['evidence_id'],
                       source_chunk_id=source['chunk_id'], source_quote=receipt['quote'], period=period,
                       answer=candidate, no_fact_gate_accept=True,
                       guarded_accept=admission['accepted'], reason=admission['reason'], elapsed_seconds=elapsed)
            memory_rows.append(row)
            if expected and not admission['accepted']:
                positive_errors.append(row['case'])
            validation = EvidenceValidator().validate(question, candidate, source['content'], [source],
                                                      analysis={'query_type': 'NUMERICAL'})
            validation_rows.append({**row, 'no_validator_accept': True,
                                    'validator_accept': validation['status'] == 'PASS',
                                    'validator_issues': validation['issues']})
        # Same fact, old supplied source, new authoritative content; no production DB is edited.
        changed = copy.deepcopy(db.chunks)
        revised_quote = re.sub(r'\$([\d,.]+)',
            lambda m: '$' + format(Decimal(m[1].replace(',', '')) + Decimal('1.23'), 'f'),
            receipt['quote'], count=1)
        if revised_quote == receipt['quote']:
            raise ValueError('A source update must actually change the financial value')
        for c in changed:
            if c['chunk_id'] == source['chunk_id']:
                c['content'] = c['content'].replace(receipt['quote'], revised_quote)
        for kind, storage, supplied, expected in (
            ('unchanged_source', db, source, True),
            ('changed_source_old_answer', SnapshotStorage(changed), source, False),
            ('deleted_source', SnapshotStorage([c for c in db.chunks if c['chunk_id'] != source['chunk_id']]), source, False)):
            result = {**base, 'sources': [supplied]}
            decision = CompanyMemory(storage).check_admission(ws, company, question, result)
            # Ablation deliberately skips authoritative rehydration but keeps the full financial gate.
            no_refresh = CompanyMemory(SnapshotStorage([source])).check_admission(ws, company, question, result)
            stale_rows.append(dict(case=f'{index:02d}_{kind}', kind=kind, expected_accept=expected,
                source_evidence_id=receipt['evidence_id'], source_chunk_id=source['chunk_id'],
                original_quote=receipt['quote'], controlled_revision_quote=revised_quote,
                refreshed_accept=decision['accepted'], no_refresh_accept=no_refresh['accepted'], reason=decision['reason']))

    # A separate retrieval-only ablation on all 12 quarter pairs in the source receipts.
    # BM25 is a labeled lexical reference, not the production hybrid system or a published paper.
    bm25 = BM25Retriever(db)
    coverage_rows = []
    for year in ('FY25', 'FY26'):
        for p1, p2 in itertools.combinations([year + 'Q' + str(q) for q in range(1, 5)], 2):
            readable = lambda p: f'Q{p[-1]} {p[:-2]}'
            question = f'Compare total revenue in {readable(p1)} and {readable(p2)}.'
            required = [r for r in receipts if r['metric'] == 'revenue' and r['period'] in (p1, p2)]
            if len(required) != 2:
                raise ValueError('Comparison reference must cover both periods')
            initial = bm25.retrieve(question, ws, company, top_k=8)
            analysis = dict(requires_multi_document=True, fiscal_periods=[p1, p2])
            supplemented = ensure_comparison_coverage(db, ws, company, initial, question, analysis)
            # Same final 8-whole-chunk budget; counts evidence IDs, not filenames or matching numbers.
            before, after = evidence_ids(initial[:8]), evidence_ids(supplemented[:8])
            def covered(ids):
                return sum(r['evidence_id'] in ids for r in required)
            coverage_rows.append(dict(question=question, required_evidence_ids=[r['evidence_id'] for r in required],
                before_fact_coverage=covered(before)/2, after_fact_coverage=covered(after)/2,
                before_complete=covered(before)==2, after_complete=covered(after)==2,
                before_chunks=[c['chunk_id'] for c in initial[:8]], after_chunks=[c['chunk_id'] for c in supplemented[:8]]))

    def decisions(rows, method, expected='expected_accept'):
        good = [r for r in rows if r[expected]]
        bad = [r for r in rows if not r[expected]]
        return dict(cases=len(rows), correct_decisions=sum(r[method]==r[expected] for r in rows),
            valid_accepted=sum(r[method] for r in good), valid_cases=len(good),
            invalid_accepted=sum(r[method] for r in bad), invalid_cases=len(bad),
            invalid_acceptance_rate=sum(r[method] for r in bad)/len(bad) if bad else None,
            valid_rejection_rate=sum(not r[method] for r in good)/len(good) if good else None)
    summary = dict(
        financial_admission={'without_fact_gate': decisions(memory_rows, 'no_fact_gate_accept'),
                             'production_gate': decisions(memory_rows, 'guarded_accept')},
        financial_validation={'without_validator': decisions(validation_rows, 'no_validator_accept'),
                              'production_validator': decisions(validation_rows, 'validator_accept')},
        admission_source_refresh={'without_refresh': decisions(stale_rows, 'no_refresh_accept'),
                                  'with_refresh': decisions(stale_rows, 'refreshed_accept')},
        retrieval_coverage=dict(questions=len(coverage_rows),
            metric_scope='Coverage of specified source-receipt evidence IDs, not exhaustive fact recall; unannotated table alternatives may also answer the question.',
            before_mean_fact_coverage=mean(r['before_fact_coverage'] for r in coverage_rows),
            after_mean_fact_coverage=mean(r['after_fact_coverage'] for r in coverage_rows),
            before_complete_questions=sum(r['before_complete'] for r in coverage_rows),
            after_complete_questions=sum(r['after_complete'] for r in coverage_rows)))
    now = datetime.datetime.now(datetime.timezone.utc)
    out = ROOT/'eval_artifacts/raw/three_claim_audit'/now.strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    report = dict(kind='source_grounded_constructed_component_ablations', created_utc=now.isoformat(),
        no_llm_calls=True, no_production_memory_writes=True, not_end_to_end=True, not_held_out=True,
        independent_human_labels=False, published_baselines_reproduced=False,
        source_corpus_sha256=digest(frozen_path), source_receipts_sha256=digest(receipts_path),
        positive_fact_receipts=len(receipts), positive_errors=positive_errors,
        code_hashes={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__).resolve(),
            ROOT/'finance-rag/orchestration/company_memory.py',ROOT/'finance-rag/orchestration/validator.py',
            ROOT/'finance-rag/orchestration/financial_facts.py',ROOT/'finance-rag/orchestration/evidence_selection.py']},
        summary=summary, memory_cases=memory_rows, validation_cases=validation_rows,
        source_refresh_cases=stale_rows, coverage_cases=coverage_rows,
        limitations=['Constructed mutations on development-corpus facts; no generalization claim.',
            'Admission source-change checks do not establish safe retrieval of already-stored memories.',
            'Source receipts are programmatic annotations; table/chart extraction truth is not independently audited.',
            'No-fact-gate and no-validator are deliberately weakened mechanism ablations, not earlier V0 runs.',
            'Coverage reference is BM25 under equal chunk count, not hybrid or HiREC; character/token costs can differ.',
            'No answer accuracy, token savings, inference-cost advantage or paper superiority is measured.'])
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(out),summary=summary),indent=2))


if __name__ == '__main__':
    main()
