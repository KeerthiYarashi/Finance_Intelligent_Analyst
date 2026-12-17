"""
Runner for V0 Baseline on the full 13-document repository.
Evaluates the standard 20-question benchmark using identical V0 configuration:
- Ingestion: PyPDFLoader on all 13 PDFs
- Chunking: RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=200)
- Embeddings: FastEmbed 'BAAI/bge-small-en-v1.5' (dim=384)
- Vectorstore: ChromaDB
- Retrieval: top k=20
- Reranker: FlashRank 'ms-marco-TinyBERT-L-2-v2' (top 4)
- LLM: ChatGroq 'qwen/qwen3.8-27b' (temperature=0.0)
- Evaluation: Exact 20 benchmark queries (17 answerable, 3 unanswerable)
"""

import os
import sys
import json
import time
import hashlib
import platform
import re
import datetime
import shutil
import statistics
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_compressors.flashrank_rerank import FlashrankRerank
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOC_DIR = PROJECT_ROOT / "data" / "raw" / "v1" / "microsoft"
OUTPUT_DIR = PROJECT_ROOT / "eval_artifacts" / "raw" / "v0_full_13docs"
V0_BACKUP_DIR = PROJECT_ROOT / "results" / "v0_13docs"
CHROMA_DIR = V0_BACKUP_DIR / "chroma_db_13docs"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
V0_BACKUP_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
RETRIEVAL_K = 20
RERANK_K = 4
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
LLM_MODEL = "qwen/qwen3.8-27b"
TEMPERATURE = 0

print("=" * 60)
print("STARTING V0 EVALUATION ON 13-DOCUMENT CORPUS")
print("=" * 60)
print(f"Project root : {PROJECT_ROOT}")
print(f"Document dir : {DOC_DIR}")
print(f"Output dir   : {OUTPUT_DIR}")
print(f"Chroma dir   : {CHROMA_DIR}")

# 1. Discover all 13 PDFs
pdf_files = sorted(list(DOC_DIR.rglob("*.pdf")))
print(f"\nDiscovered {len(pdf_files)} PDF documents:")
manifest = []
for p in pdf_files:
    with open(p, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print(f"  - {p.name:30s} ({p.stat().st_size:,} bytes) sha256: {sha[:16]}")
    manifest.append({
        "filename": p.name,
        "path": str(p),
        "size_bytes": p.stat().st_size,
        "sha256": sha
    })

assert len(pdf_files) == 13, f"Expected 13 PDFs, found {len(pdf_files)}!"

with open(V0_BACKUP_DIR / "corpus_manifest.json", "w") as f:
    json.dump(manifest, f, indent=2)

# 2. Ingest and Chunk
all_docs = []
for p in pdf_files:
    loader = PyPDFLoader(str(p))
    docs = loader.load()
    fn = p.name
    
    # Extract metadata
    m_yr = re.search(r"FY(\d+)", fn)
    year = int("20" + m_yr.group(1)) if m_yr else None
    m_q = re.search(r"(Q\d)", fn)
    quarter = m_q.group(1) if m_q else ("Annual" if "Annual" in fn else None)
    
    for d in docs:
        d.metadata["filename"] = fn
        d.metadata["source"] = fn
        d.metadata["year"] = year
        d.metadata["quarter"] = quarter
        
    all_docs.extend(docs)

print(f"\nTotal pages loaded across 13 PDFs: {len(all_docs)}")

splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    length_function=len
)
chunks = splitter.split_documents(all_docs)
print(f"Total chunks generated: {len(chunks)}")

# 3. Build Vector Store
embedding = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)

if CHROMA_DIR.exists():
    try:
        shutil.rmtree(CHROMA_DIR)
    except Exception as e:
        print(f"Warning clearing chroma dir: {e}")

print("Building Chroma vectorstore for 13 documents...")
t0_embed = time.time()
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embedding,
    persist_directory=str(CHROMA_DIR)
)
print(f"Chroma index built in {time.time() - t0_embed:.2f}s with {vectorstore._collection.count()} chunks.")

# 4. Setup Retrieval, Reranker, and Generator
reranker = FlashrankRerank(top_n=RERANK_K)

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
llm = ChatGroq(model=LLM_MODEL, temperature=TEMPERATURE)


def retrieve_documents(question: str, k: int = RETRIEVAL_K):
    results = vectorstore.similarity_search_with_relevance_scores(question, k=k)
    structured = []
    for rank, (doc, score) in enumerate(results, 1):
        structured.append({
            "rank": rank,
            "source": doc.metadata.get("filename", ""),
            "page": doc.metadata.get("page", -1),
            "quarter": doc.metadata.get("quarter", ""),
            "year": doc.metadata.get("year", ""),
            "score": round(float(score), 4),
            "text": doc.page_content,
            "document": doc,
        })
    return structured


def rerank_documents(question: str, retrieved: list):
    docs = [r["document"] for r in retrieved]
    if not docs:
        return []
    return reranker.compress_documents(documents=docs, query=question)


def build_context(documents) -> str:
    blocks = []
    for doc in documents:
        src = doc.metadata.get("filename", "Unknown")
        pg = doc.metadata.get("page", "?")
        blocks.append(f"[Source: {src}, Page: {pg}]\n{doc.page_content}")
    return "\n\n---\n\n".join(blocks)


def extract_citations(documents) -> list:
    seen, cites = set(), []
    for doc in documents:
        f = doc.metadata.get("filename", "Unknown")
        p = doc.metadata.get("page", "?")
        display_p = p + 1 if isinstance(p, int) else p
        key = f"{f}_{display_p}"
        if key not in seen:
            seen.add(key)
            cites.append({
                "file": f,
                "page": display_p,
                "year": doc.metadata.get("year"),
                "quarter": doc.metadata.get("quarter")
            })
    return cites


def call_llm_with_retry(question: str, reranked_docs, max_retries=3):
    context = build_context(reranked_docs)
    msg = prompt.format(context=context, question=question)
    for attempt in range(max_retries):
        try:
            resp = llm.invoke(msg)
            text = resp.content
            if isinstance(text, list):
                text = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in text)
            return text, extract_citations(reranked_docs)
        except Exception as e:
            print(f"    LLM error on attempt {attempt+1}/{max_retries}: {e}")
            if "429" in str(e) or "rate_limit" in str(e).lower():
                time.sleep(15 * (attempt + 1))
            else:
                time.sleep(3)
    return "The information is not available in the uploaded documents.", extract_citations(reranked_docs)


# 5. Load 20-Question Benchmark Dataset
dataset_path = PROJECT_ROOT / "results" / "v0" / "evaluation_dataset.json"
with open(dataset_path, "r", encoding="utf-8") as f:
    eval_dataset = json.load(f)

print(f"\nLoaded {len(eval_dataset)} questions from benchmark dataset.")

# 6. Execute Benchmark
all_results = []
for idx, q_item in enumerate(eval_dataset, 1):
    qid = q_item["question_id"]
    question = q_item["question"]
    print(f"[{idx:02d}/20] Evaluating {qid}: {question[:60]}...")
    
    t_start = time.time()
    
    # Retrieval
    t0_ret = time.time()
    retrieved = retrieve_documents(question, k=RETRIEVAL_K)
    t_ret = time.time() - t0_ret
    
    # Reranking
    t0_rerank = time.time()
    reranked = rerank_documents(question, retrieved)
    t_rerank = time.time() - t0_rerank
    
    # Generation
    t0_gen = time.time()
    ans, citations = call_llm_with_retry(question, reranked)
    t_gen = time.time() - t0_gen
    
    t_tot = time.time() - t_start
    
    # Top 20 serializable
    top20_serialized = []
    for r in retrieved:
        top20_serialized.append({
            "rank": r["rank"],
            "source": r["source"],
            "page": r["page"],
            "quarter": r["quarter"],
            "year": r["year"],
            "score": r["score"],
            "snippet": r["text"][:120].replace("\n", " ")
        })
        
    top4_serialized = []
    for doc in reranked:
        top4_serialized.append({
            "source": doc.metadata.get("filename", ""),
            "page": doc.metadata.get("page", -1),
            "quarter": doc.metadata.get("quarter", ""),
            "snippet": doc.page_content[:120].replace("\n", " ")
        })
        
    rec = {
        "question_id": qid,
        "question": question,
        "category": q_item["category"],
        "answerable": q_item["answerable"],
        "expected_answer": q_item["expected_answer"],
        "acceptable_keywords": q_item.get("acceptable_keywords", []),
        "relevant_sources": q_item.get("relevant_sources", []),
        "relevant_pages": q_item.get("relevant_pages", []),
        "required_quarters": q_item.get("required_quarters", []),
        "generated_answer": ans,
        "citations": citations,
        "retrieved_top20": top20_serialized,
        "reranked_top4": top4_serialized,
        "latency": {
            "retrieval": t_ret,
            "reranking": t_rerank,
            "generation": t_gen,
            "total": t_tot
        },
        "git_commit_hash": "1891c9a7395451dc8c686f5b110f49be8fa81d6e",
        "config": "v0_baseline_13docs"
    }
    
    all_results.append(rec)
    
    # Save per-question JSON trace
    out_file = OUTPUT_DIR / f"{qid}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=2)

# Save JSONL backup
jsonl_file = V0_BACKUP_DIR / "evaluation_results.jsonl"
with open(jsonl_file, "w", encoding="utf-8") as f:
    for r in all_results:
        f.write(json.dumps(r) + "\n")

print("\n" + "=" * 60)
print(f"V0 13-DOC EVALUATION COMPLETE. Saved {len(all_results)} traces to {OUTPUT_DIR}")
print("=" * 60)
