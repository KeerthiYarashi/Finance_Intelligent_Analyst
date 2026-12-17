import json
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.validator import EvidenceValidator

study_dir = r"eval_artifacts\research_studies\20261018T225157518299Z\live"
files = glob.glob(os.path.join(study_dir, "*.json"))

validator = EvidenceValidator()

# Answers extracted from the live traces before abstention:
answers = {
    "Q02": "Based on the provided context, the net income for Q2 FY26 was **$38.5** (in billions).\n\n**Source:**\n*   **Source 2** (Press Release)",
    "Q12": "Based on the provided context, specifically **Source 1** (Investor Metrics table), the revenue growth for **Windows OEM and Devices** in Q4 FY26 was **(7)%** (or **(7)% in constant currency**).",
    "Q15": "In Q4 FY26, Microsoft reported total revenue of $90.0 billion, up 18% year-over-year, with Intelligent Cloud driving the largest segment at $39.3 billion (up 32%) and Productivity and Business Processes contributing $37.8 billion (up 14%). Net income reached $35.8 billion, a 31% increase, resulting in diluted earnings per share of $4.81, up 32%. The company returned $10.2 billion to shareholders through $6.8 billion in dividends and $3.4 billion in share repurchases, while capital expenditures totaled $41.0 billion.",
    "Q16": "Yes, a per-share dividend amount and record date were declared.\n\nAccording to the primary financial tables in the Microsoft FY25 Annual Report (specifically the **Dividends Per Share** table and note), Microsoft declared dividends of **$0.83 per share**."
}

for qid, ans in answers.items():
    candidate_files = [f for f in files if os.path.basename(f).startswith(f"{qid}_") and "v1_graph" in os.path.basename(f)]
    if not candidate_files:
        candidate_files = [f for f in files if os.path.basename(f).startswith(f"{qid}_")]
    matching = candidate_files[0]
    
    with open(matching, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    question = data.get("question") or data.get("query")
    sources = data.get("sources", [])
    context = data.get("context", "")
    if not context.strip():
        context = "\n".join(s.get("content") or "" for s in sources)
    analysis = data.get("analysis", {})
    calc = data.get("calculation")

    print(f"\n==================== {qid} ====================")
    print(f"Question: {question}")
    print(f"Answer: {ans[:80]}...")
    
    res = validator.validate(
        question=question,
        answer=ans,
        context_str=context,
        sources=sources,
        calculation_result=calc,
        analysis=analysis
    )
    print(f"Current Validation Status: {res.get('status')}")
    if res.get('issues'):
        print(f"Current Issues: {json.dumps(res.get('issues'), indent=2)}")
    else:
        print("PASS! No issues.")
