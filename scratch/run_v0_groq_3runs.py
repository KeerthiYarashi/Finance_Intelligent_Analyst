"""
Executes 3 runs of V0 Generation using Groq qwen/qwen3.8-27b (identical model, provider, temperature as V1).
Uses the existing V0 13-doc top-4 reranked chunks.
Computes Coverage (Answered / Answerable) and Precision (Correct / Answered).
"""

import os
import sys
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

load_dotenv()
sys.path.insert(0, '.')
from eval_artifacts.compute_metrics import load_gold_dataset, is_abstention_text, matches_gold_source

gold_list = load_gold_dataset()
gold_map = {q["question_id"]: q for q in gold_list}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
V0_RAW_DIR = PROJECT_ROOT / "eval_artifacts" / "raw" / "v0"
OUTPUT_BASE = PROJECT_ROOT / "results" / "v0_13docs"

PROMPT_TEMPLATE = """Answer only from the provided context.

If the answer cannot be determined from the provided context,
say that the information is not available in the uploaded documents.

Do not use outside knowledge. Do not guess. Do not invent numerical values.

When possible, cite the source document and page.

Context:
{context}

Question:
{question}
"""

prompt = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
llm = ChatGroq(model="qwen/qwen3.8-27b", temperature=0.0)

def build_context(reranked_top4) -> str:
    blocks = []
    for doc in reranked_top4:
        src = doc.get("source", "Unknown")
        pg = doc.get("page", "?")
        blocks.append(f"[Source: {src}, Page: {pg}]\n{doc.get('snippet', '')}")
    return "\n\n---\n\n".join(blocks)

def extract_citations(reranked_top4) -> list:
    seen, cites = set(), []
    for doc in reranked_top4:
        f = doc.get("source", "Unknown")
        p = doc.get("page", "?")
        display_p = p + 1 if isinstance(p, int) and p >= 0 else p
        key = f"{f}_{display_p}"
        if key not in seen:
            seen.add(key)
            cites.append({"file": f, "page": display_p, "quarter": doc.get("quarter")})
    return cites

# Load pre-reranked V0 data
v0_queries = []
for q in gold_list:
    qid = q["question_id"]
    with open(V0_RAW_DIR / f"{qid}.json", "r", encoding="utf-8") as f:
        v0_queries.append(json.load(f))

all_runs_metrics = []

for run_idx in range(1, 4):
    print(f"\n==========================================")
    print(f"RUNNING V0 GENERATION ON GROQ (Run {run_idx}/3)")
    print(f"==========================================")
    run_dir = OUTPUT_BASE / f"groq_run_{run_idx}"
    run_dir.mkdir(parents=True, exist_ok=True)
    
    run_records = []
    
    for q_data in v0_queries:
        qid = q_data["question_id"]
        question = q_data["question"]
        reranked = q_data.get("reranked_top4", [])
        context = build_context(reranked)
        msg = prompt.format(context=context, question=question)
        
        # Invoke Groq with retry
        ans_text = ""
        t0 = time.time()
        for attempt in range(5):
            try:
                resp = llm.invoke(msg)
                ans_text = resp.content
                if isinstance(ans_text, list):
                    ans_text = "".join(b.get("text","") if isinstance(b,dict) else str(b) for b in ans_text)
                break
            except Exception as e:
                print(f"  [{qid}] Groq error (attempt {attempt+1}): {e}")
                time.sleep(10 * (attempt + 1))
        t_gen = time.time() - t0
        
        cites = extract_citations(reranked)
        rec = {
            "question_id": qid,
            "question": question,
            "answerable": q_data["answerable"],
            "expected_answer": q_data["expected_answer"],
            "acceptable_keywords": q_data.get("acceptable_keywords", []),
            "generated_answer": ans_text,
            "citations": cites,
            "retrieved_top20": q_data.get("retrieved_top20", []),
            "reranked_top4": reranked,
            "latency": {
                "retrieval": q_data["latency"]["retrieval"],
                "reranking": q_data["latency"]["reranking"],
                "generation": t_gen,
                "total": q_data["latency"]["retrieval"] + q_data["latency"]["reranking"] + t_gen
            },
            "llm_model": "qwen/qwen3.8-27b (Groq)"
        }
        
        with open(run_dir / f"{qid}.json", "w", encoding="utf-8") as outf:
            json.dump(rec, outf, indent=2)
            
        run_records.append(rec)
        print(f"  [{run_idx}/3] {qid}: gen {t_gen:.2f}s | {ans_text[:60].replace(chr(10), ' ')}")
        time.sleep(1.0) # pacing for Groq TPM
        
    # Evaluate Run
    ans_count = 0
    cor_count = 0
    par_count = 0
    inc_count = 0
    cor_abs = 0
    fal_abs = 0
    
    for r in run_records:
        qid = r["question_id"]
        gold = gold_map[qid]
        ans = r["generated_answer"]
        abstained = is_abstention_text(ans)
        kws = gold.get("acceptable_keywords", [])
        found_kw = [kw for kw in kws if str(kw).lower() in ans.lower()]
        
        if gold["answerable"]:
            if abstained:
                fal_abs += 1
            else:
                ans_count += 1
                if kws and len(found_kw) == len(kws):
                    cor_count += 1
                elif found_kw:
                    par_count += 1
                elif not kws:
                    par_count += 1
                else:
                    inc_count += 1
        else:
            if abstained:
                cor_abs += 1
            else:
                inc_count += 1
                
    coverage = ans_count / 17.0
    precision_strict = cor_count / ans_count if ans_count > 0 else 0.0
    precision_lenient = (cor_count + par_count) / ans_count if ans_count > 0 else 0.0
    
    run_summary = {
        "run": run_idx,
        "answerable_queries": 17,
        "answered_queries": ans_count,
        "coverage": coverage,
        "correct_strict": cor_count,
        "partial": par_count,
        "incorrect": inc_count,
        "false_abstentions": fal_abs,
        "correct_abstentions": cor_abs,
        "precision_strict": precision_strict,
        "precision_lenient": precision_lenient
    }
    all_runs_metrics.append(run_summary)
    print(f"\nRUN {run_idx} SUMMARY:")
    print(json.dumps(run_summary, indent=2))

with open(OUTPUT_BASE / "groq_3runs_summary.json", "w", encoding="utf-8") as f:
    json.dump(all_runs_metrics, f, indent=2)

print("\nAll 3 Groq runs for V0 complete.")
