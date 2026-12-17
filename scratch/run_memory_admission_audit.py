"""Reproduce a synthetic admission-function audit, never a RAG accuracy score.

Both implementations receive the same service-double evidence. No document
content is transferred and no persistent database records are changed.
"""
import argparse
import copy
import datetime
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'finance-rag'))
from scratch.test_financial_memory_admission import FinancialMemoryAdmissionTests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True,
                        help='Preserved pre-change snapshot directory')
    args = parser.parse_args()
    baseline_file = args.baseline / 'finance-rag/orchestration/company_memory.py'
    spec = importlib.util.spec_from_file_location('baseline_company_memory', baseline_file)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    cases = [
        ('supported', True, {}),
        ('equivalent_scale', True, {'answer': 'FY26 Q3 revenue was $10,000 million.'}),
        ('wrong_metric_value', False, {'answer': 'FY26 Q3 revenue was $2 billion.'}),
        ('wrong_period', False, {'answer': 'FY26 Q4 revenue was $10 billion.'}),
        ('wrong_scale', False, {'answer': 'FY26 Q3 revenue was $10 million.'}),
        ('wrong_currency', False, {'answer': 'FY26 Q3 revenue was EUR 10 billion.'}),
        ('failed_validation', False, {'validation': {'status': 'FAIL'}}),
        ('abstention_flag', False, {'abstained': True}),
        ('extra_unsupported_claim', False, {'answer': 'FY26 Q3 revenue was $10 billion. Growth was 99%.'}),
        ('stale_evidence', False, {'fresh_content': 'FY26 Q3 revenue was $11 billion.'}),
        ('foreign_workspace', False, {'fresh_workspace': 'foreign'}),
        ('fabricated_evidence', False, {'fake_evidence': True}),
    ]
    rows = []
    for name, expected, changes in cases:
        fixture = FinancialMemoryAdmissionTests()
        fixture.setUp()
        result = copy.deepcopy(fixture.result)
        for key, value in changes.items():
            if key == 'fresh_content':
                fixture.db.get_chunks_by_evidence_ids.return_value[0]['content'] = value
            elif key == 'fresh_workspace':
                fixture.db.get_chunks_by_evidence_ids.return_value[0]['workspace_id'] = value
            elif key == 'fake_evidence':
                result['sources'][0]['evidence_ids'] = ['ev_fake']
            else:
                result[key] = value
        old = baseline.CompanyMemory(fixture.db).admit('ws', 'acme', fixture.query, copy.deepcopy(result))
        receipt = fixture.memory.check_admission('ws', 'acme', fixture.query, result)
        rows.append({'case': name, 'expected_admit': expected, 'baseline_admitted': bool(old),
                     'revised_admitted': receipt['accepted'], 'revised_reason': receipt['reason']})
    now = datetime.datetime.now(datetime.timezone.utc)
    report = {'kind': 'synthetic_memory_admission_contract_audit',
              'not_end_to_end_rag_benchmark': True,
              'baseline_snapshot': str(args.baseline), 'created_utc': now.isoformat(), 'cases': rows}
    report['summary'] = {
        model: {
            'correct_decisions': sum(r[model + '_admitted'] == r['expected_admit'] for r in rows),
            'incorrect_admissions': sum(r[model + '_admitted'] and not r['expected_admit'] for r in rows),
            'incorrect_rejections': sum(not r[model + '_admitted'] and r['expected_admit'] for r in rows),
        } for model in ('baseline', 'revised')}
    out = ROOT / 'eval_artifacts/raw/memory_admission_audit'
    out.mkdir(exist_ok=True)
    path = out / f"synthetic_{now.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report['summary'], indent=2))
    print(path)


if __name__ == '__main__':
    main()
