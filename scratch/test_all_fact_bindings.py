import json, glob, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))

from orchestration.financial_facts import (
    facts, source_facts, same_fact, table_quantities,
    same_quantity, consistent_with_reported_rounding, quantities
)
from orchestration.fiscal_periods import extract_fiscal_periods

study_dir = r"eval_artifacts\research_studies\20261018T225157518299Z\live"
bm_path = r"eval_artifacts\research_studies\20261018T225157518299Z\benchmark_proposed.json"

with open(bm_path, 'r', encoding='utf-8') as f:
    bm = json.load(f)
expected = {item['id']: item for item in bm.get('items', [])}

def test_fact_bindings(question, answer, sources, context_str=""):
    from orchestration.abstention import AbstentionPolicy
    ap = AbstentionPolicy()
    if ap._is_llm_abstention(answer):
        return {'status': 'PASS', 'issues': [], 'checked_claims': 0}
    periods = extract_fiscal_periods(question)
    default = next(iter(periods)) if len(periods) == 1 else None
    claims = facts(answer, default)
    supplied = [f for source in sources for f in source_facts(source)]
    table_values = [item for source in sources for item in table_quantities(source)]
    if not supplied and not any(s.get('content') for s in sources):
        supplied = facts(context_str)
    issues, checked = [], 0
    for claim in claims:
        comparable = [f for f in supplied if f['metric'] == claim['metric']]
        if comparable:
            checked += 1
            table_support = any(
                item['metric'] == claim['metric']
                and same_quantity(claim['quantity'], item['quantity'])
                and (not item.get('period') or item['period'] == claim['period'])
                for item in table_values
            )
            prose_support = any(same_fact(claim, candidate) for candidate in comparable)
            exact_table_support = any(
                item['metric'] == claim['metric']
                and same_quantity(claim['quantity'], item['quantity'])
                for item in table_values
            )
            rounding_support = exact_table_support and any(
                candidate['period'] == claim['period']
                and consistent_with_reported_rounding(claim['quantity'], candidate['quantity'])
                for candidate in comparable
            )
            if not (table_support or prose_support or rounding_support):
                issues.append({
                    'severity': 'hard_fail',
                    'claim': claim,
                    'detail': 'Financial value is not supported for the stated metric and fiscal period.'
                })
    return {'status': 'FAIL' if issues else 'PASS', 'issues': issues, 'checked_claims': checked}

for arm in ['v1_graph', 'v1_hybrid']:
    print(f"\n{'='*60}\nTesting Fact Bindings for {arm}\n{'='*60}")
    files = sorted(glob.glob(os.path.join(study_dir, f"Q*_{arm}.json")))
    for fpath in files:
        qid = os.path.basename(fpath).split('_')[0]
        with open(fpath, 'r', encoding='utf-8') as f:
            d = json.load(f)
        
        # Get generated answer before abstention if available
        ans = None
        for step in d.get('trace', []):
            if step.get('node') == 'generate':
                ans = step.get('state', {}).get('answer')
                break
        if not ans and d.get('self_correction'):
            ans = d.get('self_correction', {}).get('original_answer')
        if not ans:
            ans = d.get('answer')
            
        sources = d.get('sources', [])
        q = d.get('question') or d.get('query')
        
        res = test_fact_bindings(q, ans, sources, d.get('context', ''))
        old_val = d.get('validation', {}).get('status')
        old_issues = [i.get('detail') for i in d.get('validation', {}).get('issues', [])]
        
        # Did it have fact validation issue before?
        had_fact_issue = any("Financial value is not supported" in str(x) for x in old_issues)
        has_new_issue = len(res['issues']) > 0
        
        if had_fact_issue or has_new_issue:
            print(f"{qid}: Old had fact issue: {had_fact_issue} -> New status: {res['status']}, New issues: {len(res['issues'])}")
            if res['issues']:
                print(f"   Detail: {res['issues']}")
        else:
            print(f"{qid}: OK (checked: {res['checked_claims']})")
