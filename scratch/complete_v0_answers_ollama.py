"""
Completes the generation step for V0 traces using local Ollama qwen3:8b.
Uses the already-computed reranked_top4 documents in eval_artifacts/raw/v0/*.json.
"""

import os
import sys
import json
import time
from pathlib import Path
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

PROJECT_ROOT = Path(__file__).resolve().parent.parent
V0_DIR = PROJECT_ROOT / "eval_artifacts" / "raw" / "v0"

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
llm = ChatOllama(model="qwen3:8b", temperature=0)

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
            cites.append({
                "file": f,
                "page": display_p,
                "quarter": doc.get("quarter")
            })
    return cites

# Process each file
for f in sorted(V0_DIR.glob("*.json")):
    with open(f, "r", encoding="utf-8") as inf:
        rec = json.load(inf)
        
    qid = rec["question_id"]
    question = rec["question"]
    reranked = rec.get("reranked_top4", [])
    
    # If already has a valid answer (not rate limited or empty), check if needed
    current_ans = rec.get("generated_answer", "")
    needs_gen = "rate limit" in current_ans.lower() or "not available in the uploaded documents" in current_ans.lower() or not current_ans
    
    if needs_gen:
        print(f"Generating with Ollama for {qid}...")
        context = build_context(reranked)
        msg = prompt.format(context=context, question=question)
        t0 = time.time()
        resp = llm.invoke(msg)
        t_gen = time.time() - t0
        
        text = resp.content
        if isinstance(text, list):
            text = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in text)
            
        cites = extract_citations(reranked)
        rec["generated_answer"] = text
        rec["citations"] = cites
        rec["latency"]["generation"] = t_gen
        rec["latency"]["total"] = rec["latency"]["retrieval"] + rec["latency"]["reranking"] + t_gen
        rec["llm_model"] = "qwen3:8b (Ollama)"
        
        with open(f, "w", encoding="utf-8") as outf:
            json.dump(rec, outf, indent=2)
            
print("All V0 traces updated with Ollama.")
