import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.financial_facts import quantities, table_quantities

with open(r'eval_artifacts\research_studies\20261018T225157518299Z\live\Q15_v1_hybrid.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

sources = d.get('sources', [])
for idx, s in enumerate(sources):
    content = s.get('content', '')
    if '41' in content:
        print(f"=== Source {idx} ({s.get('document_id')}) ===")
        for line in content.splitlines():
            if '41' in line:
                print("Line:", repr(line))
        print("table_quantities from source:", [t for t in table_quantities(s) if '41' in str(t)])
        print("quantities from source:", [q for q in quantities(content) if '41' in str(q)])
