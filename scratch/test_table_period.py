import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))

from orchestration.financial_facts import table_quantities, quantities, same_quantity
from orchestration.fiscal_periods import extract_fiscal_periods

for qid in ["Q02", "Q12", "Q15", "Q16"]:
    fpath = f"eval_artifacts/research_studies/20261018T225157518299Z/live/{qid}_v1_graph.json"
    if not os.path.exists(fpath):
        continue
    with open(fpath, "r", encoding="utf-8") as f:
        d = json.load(f)
    print(f"\n--- {qid} ---")
    sources = d.get("sources", [])
    for idx, s in enumerate(sources):
        tq = table_quantities(s)
        if tq:
            metrics_found = {x['metric'] for x in tq if x['metric']}
            print(f"Source {idx} ({s.get('document_id')}): {len(tq)} items, metrics: {metrics_found}")
