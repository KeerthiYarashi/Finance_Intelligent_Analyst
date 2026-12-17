# ── V0 Frozen Configuration ──────────────────────────────────
CHUNK_SIZE      = 1200
CHUNK_OVERLAP   = 200
RETRIEVAL_K     = 20
RERANK_K        = 4
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM   = 384
LLM_MODEL       = "qwen/qwen3.8-27b"
TEMPERATURE     = 0
REBUILD_INDEX   = True

# ── Imports ──────────────────────────────────────────────────
import os, sys, json, time, hashlib, platform, re, datetime
import shutil, statistics, importlib.metadata
from pathlib import Path
from typing import TypedDict, List, Dict, Any

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_compressors.flashrank_rerank import FlashrankRerank
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from dotenv import load_dotenv
load_dotenv()  # Ensure GROQ_API_KEY is loaded
from langgraph.graph import StateGraph, START, END
import pandas as pd

# ── Paths ────────────────────────────────────────────────────
_cwd = Path.cwd()
PROJECT_ROOT = _cwd.parent if _cwd.name == "notebooks" else _cwd
DATA_DIR     = PROJECT_ROOT / "finance-rag" / "data"
RESULTS_DIR  = PROJECT_ROOT / "results" / "v0"
CHROMA_DIR   = RESULTS_DIR / "chroma_db_clean"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

print(f"Project root : {PROJECT_ROOT}")
print(f"Data dir     : {DATA_DIR}")
print(f"Results dir  : {RESULTS_DIR}")

# ── Environment Snapshot ─────────────────────────────────────
print("=== V0 ENVIRONMENT ===")
print(f"Python  : {sys.version.split()[0]}")
print(f"OS      : {platform.system()} {platform.release()}")

for pkg in ["langchain","langgraph","chromadb","fastembed","flashrank","pypdf","pandas"]:
    try:
        print(f"{pkg:12s}: {importlib.metadata.version(pkg)}")
    except importlib.metadata.PackageNotFoundError:
        print(f"{pkg:12s}: MISSING")

print(f"\nEmbedding    : {EMBEDDING_MODEL}")
print(f"LLM          : {LLM_MODEL} (temp={TEMPERATURE})")
print(f"Chunk size   : {CHUNK_SIZE} / overlap {CHUNK_OVERLAP}")
print(f"Retrieval k  : {RETRIEVAL_K}")
print(f"Rerank k     : {RERANK_K}")

# ── Discover and fingerprint PDFs ────────────────────────────
pdf_files = sorted(list(DATA_DIR.glob("*.pdf")))
corpus_manifest = []

for p in pdf_files:
    with open(p, "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()
    corpus_manifest.append({
        "filename": p.name,
        "size_bytes": p.stat().st_size,
        "sha256": h,
    })

corpus_fingerprint = hashlib.sha256(
    json.dumps(corpus_manifest, sort_keys=True).encode()
).hexdigest()

print(f"PDFs discovered  : {len(corpus_manifest)}")
print(f"Corpus fingerprint: {corpus_fingerprint[:16]}...")

# ── Load pages ──────────────────────────────────────────────
all_documents = []
corpus_table = []

for pdf_path in pdf_files:
    loader = PyPDFLoader(str(pdf_path))
    docs = loader.load()
    fn = pdf_path.name
    chars = sum(len(d.page_content) for d in docs)
    empty = sum(1 for d in docs if not d.page_content.strip())

    match = re.search(r"FY(\d+)(Q\d)", fn)
    year = int("20" + match.group(1)) if match else None
    quarter = match.group(2) if match else None

    for d in docs:
        d.metadata["filename"] = fn
        d.metadata["year"] = year
        d.metadata["quarter"] = quarter

    corpus_table.append({
        "File": fn, "Quarter": f"FY{year} {quarter}" if year else "?",
        "Pages": len(docs), "Empty": empty, "Characters": chars
    })
    all_documents.extend(docs)

print(f"Total pages loaded: {len(all_documents)}\n")
pd.DataFrame(corpus_table)

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, length_function=len
)
chunks = text_splitter.split_documents(all_documents)
lengths = [len(c.page_content) for c in chunks]

print(f"Total chunks : {len(chunks)}")
print(f"Min length   : {min(lengths)}")
print(f"Max length   : {max(lengths)}")
print(f"Mean length  : {sum(lengths)/len(lengths):.0f}")
print(f"Median length: {statistics.median(lengths):.0f}")

# Metadata completeness check
missing = {"source": 0, "page": 0, "year": 0, "quarter": 0}
for c in chunks:
    for key in missing:
        if c.metadata.get(key) is None:
            missing[key] += 1
print(f"\nMissing metadata: {missing}")

embedding_model = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)
test_vec = embedding_model.embed_query("revenue test")
assert len(test_vec) == EMBEDDING_DIM, f"Dimension mismatch: {len(test_vec)} vs {EMBEDDING_DIM}"

if REBUILD_INDEX:
    print(f"Initializing clean V0 DB at {CHROMA_DIR}")
    # If directory exists from a previous run, use Chroma internal clear to bypass Windows file locks
    if CHROMA_DIR.exists():
        try:
            old_db = Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embedding_model)
            old_db.delete_collection()
        except Exception as e:
            print(f"Warning: Could not delete collection internally: {e}")
    
    print("Building V0 ChromaDB index...")
    vectorstore = Chroma.from_documents(
        documents=chunks, embedding=embedding_model,
        persist_directory=str(CHROMA_DIR)
    )
else:
    vectorstore = Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embedding_model)

indexed_count = vectorstore._collection.count()
print(f"\nEmbedding model : {EMBEDDING_MODEL}")
print(f"Embedding dim   : {EMBEDDING_DIM}")
print(f"Indexed chunks  : {indexed_count}")
print(f"Database path   : {CHROMA_DIR}")
assert indexed_count == len(chunks), f"INTEGRITY ERROR: Indexed chunks ({indexed_count}) != Generated chunks ({len(chunks)})!"


def retrieve_documents(question: str, k: int = RETRIEVAL_K):
    """Return top-k documents with similarity scores as structured dicts."""
    results = vectorstore.similarity_search_with_relevance_scores(question, k=k)
    structured = []
    for rank, (doc, score) in enumerate(results, 1):
        structured.append({
            "rank": rank,
            "source": doc.metadata.get("filename", ""),
            "page": doc.metadata.get("page", -1),
            "quarter": doc.metadata.get("quarter", ""),
            "year": doc.metadata.get("year", ""),
            "score": round(score, 4),
            "text": doc.page_content,
            "document": doc,
        })
    return structured

# Quick sanity test
_test = retrieve_documents("What was Microsoft's revenue?", k=3)
print(f"Retrieval test: {len(_test)} docs returned")
print(f"  Top-1: {_test[0]['source']} p{_test[0]['page']} (score={_test[0]['score']})")

reranker = FlashrankRerank(top_n=RERANK_K)

def rerank_documents(question: str, retrieved: list):
    """Rerank retrieved documents using FlashRank. Returns top-RERANK_K."""
    docs = [r["document"] for r in retrieved]
    if not docs:
        return []
    return reranker.compress_documents(documents=docs, query=question)

# Quick sanity test
_reranked = rerank_documents("What was Microsoft's revenue?", _test)
print(f"Reranker test: {len(_test)} → {len(_reranked)} docs")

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

llm = ChatGroq(
    model=LLM_MODEL,
    temperature=TEMPERATURE,
    # num_ctx not needed for Groq
)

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
            cites.append({"file": f, "page": display_p,
                          "year": doc.metadata.get("year"),
                          "quarter": doc.metadata.get("quarter")})
    return cites

def generate_answer(question: str, reranked_docs):
    context = build_context(reranked_docs)
    msg = prompt.format(context=context, question=question)
    resp = llm.invoke(msg)
    text = resp.content
    if isinstance(text, list):
        text = "".join(b.get("text","") if isinstance(b,dict) else str(b) for b in text)
    return text, extract_citations(reranked_docs)

class RAGState(TypedDict):
    question: str
    retrieved: list          # list of structured dicts from retrieve_documents
    reranked: List[Document] # list of Documents after FlashRank
    context: str
    answer: str
    citations: list
    latency: Dict[str, float]

def retrieve_node(state: RAGState):
    t0 = time.time()
    docs = retrieve_documents(state["question"])
    return {"retrieved": docs, "latency": {**state.get("latency",{}), "retrieval": time.time()-t0}}

def rerank_node(state: RAGState):
    t0 = time.time()
    reranked = rerank_documents(state["question"], state.get("retrieved", []))
    return {"reranked": reranked, "latency": {**state.get("latency",{}), "reranking": time.time()-t0}}

def generate_node(state: RAGState):
    t0 = time.time()
    docs = state.get("reranked", [])
    if not docs:
        return {"answer": "No evidence retrieved.", "context": "", "citations": [],
                "latency": {**state.get("latency",{}), "generation": time.time()-t0}}
    answer, citations = generate_answer(state["question"], docs)
    lat = state.get("latency", {})
    lat["generation"] = time.time() - t0
    lat["total"] = sum(lat.values())
    return {"answer": answer, "context": build_context(docs), "citations": citations, "latency": lat}

workflow = StateGraph(RAGState)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("rerank", rerank_node)
workflow.add_node("generate", generate_node)
workflow.add_edge(START, "retrieve")
workflow.add_edge("retrieve", "rerank")
workflow.add_edge("rerank", "generate")
workflow.add_edge("generate", END)

rag_graph = workflow.compile()
print("LangGraph compiled: START → retrieve → rerank → generate → END")

# ── Graph Visualization ──────────────────────────────────────
# from IPython.display import Image, display
try:
    pass
#     display(Image(rag_graph.get_graph().draw_mermaid_png()))
except Exception as e:
    print(f"Could not render graph: {e}")

def answer_question(question: str) -> dict:
    """Run a single question through the full V0 pipeline."""
    initial = {
        "question": question, "retrieved": [], "reranked": [],
        "context": "", "answer": "", "citations": [], "latency": {}
    }
    return rag_graph.invoke(initial)

EVALUATION_DATASET = [
    # ── A. Direct Factual ────────────────────────────────────
    {
        "question_id": "Q01",
        "question": "What was Microsoft's total revenue in Q4 FY26?",
        "category": "direct_factual",
        "answerable": True,
        "expected_answer": "$90.0 billion ($90,007 million)",
        "acceptable_keywords": ["90", "90,007", "90.0"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Three Months Ended June 30, 2026 — Revenue line"
    },
    {
        "question_id": "Q02",
        "question": "What was net income in Q2 FY26?",
        "category": "direct_factual",
        "answerable": True,
        "expected_answer": "$38.458 billion ($38,458 million)",
        "acceptable_keywords": ["38.458", "38,458", "38.5"],
        "relevant_sources": ["PressReleaseFY26Q2.pdf"],
        "relevant_pages": [0, 2],
        "required_quarters": ["Q2"],
        "notes": "Three Months Ended December 31, 2025 — Net income line"
    },
    {
        "question_id": "Q03",
        "question": "How much did Microsoft return to shareholders in Q2 FY26?",
        "category": "direct_factual",
        "answerable": True,
        "expected_answer": "$12.7 billion in dividends and share repurchases",
        "acceptable_keywords": ["12.7"],
        "relevant_sources": ["PressReleaseFY26Q2.pdf"],
        "relevant_pages": [1],
        "required_quarters": ["Q2"],
        "notes": "Header paragraph mentions $12.7 billion"
    },
    # ── B. Numerical Extraction ──────────────────────────────
    {
        "question_id": "Q04",
        "question": "What was Microsoft's full-year FY26 revenue?",
        "category": "numerical_extraction",
        "answerable": True,
        "expected_answer": "$331.8 billion ($331,839 million)",
        "acceptable_keywords": ["331", "331,839", "331.8"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Twelve Months Ended June 30, 2026 — Revenue line in Q4 report"
    },
    {
        "question_id": "Q05",
        "question": "What was the annual revenue run rate of Microsoft's AI business?",
        "category": "numerical_extraction",
        "answerable": True,
        "expected_answer": "$37 billion, up 123%",
        "acceptable_keywords": ["37 billion", "37B", "$37"],
        "relevant_sources": ["PressReleaseFY26Q1.pdf", "PressReleaseFY26Q2.pdf",
                             "PressReleaseFY26Q3.pdf", "PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": [],
        "notes": "CEO quote appears in press release header section"
    },
    # ── C. Numerical Reasoning ───────────────────────────────
    {
        "question_id": "Q06",
        "question": "What was the operating margin in each quarter of FY26, and is the trend rising or falling?",
        "category": "numerical_reasoning",
        "answerable": True,
        "expected_answer": "Requires calculation: Operating Income / Revenue for each quarter",
        "acceptable_keywords": [],
        "relevant_sources": ["PressReleaseFY26Q1.pdf", "PressReleaseFY26Q2.pdf",
                             "PressReleaseFY26Q3.pdf", "PressReleaseFY26Q4.pdf"],
        "relevant_pages": [1, 2],
        "required_quarters": ["Q1", "Q2", "Q3", "Q4"],
        "notes": "Cross-quarter calculation. V0 previously retrieved only 2/4 quarters."
    },
    {
        "question_id": "Q07",
        "question": "What was the YoY revenue growth rate for Q4 FY26?",
        "category": "numerical_reasoning",
        "answerable": True,
        "expected_answer": "18% ($90,007M vs $76,441M)",
        "acceptable_keywords": ["18%", "18 percent"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Directly stated in press release header; also calculable from revenue table"
    },
    # ── D. Cross-Quarter Comparison ──────────────────────────
    {
        "question_id": "Q08",
        "question": "Compare net income across all four quarters of FY26. Which quarter had the highest?",
        "category": "cross_quarter_comparison",
        "answerable": True,
        "expected_answer": "Q2 had the highest net income at $38,458M. Q1: ~$27,747M, Q3: $31,778M, Q4: $35,766M",
        "acceptable_keywords": ["Q2", "38,458", "38.458", "highest"],
        "relevant_sources": ["PressReleaseFY26Q1.pdf", "PressReleaseFY26Q2.pdf",
                             "PressReleaseFY26Q3.pdf", "PressReleaseFY26Q4.pdf"],
        "relevant_pages": [2, 3, 9, 10],
        "required_quarters": ["Q1", "Q2", "Q3", "Q4"],
        "notes": "All four income statements needed. V0 previously missed Q3."
    },
    # ── E. Temporal ──────────────────────────────────────────
    {
        "question_id": "Q09",
        "question": "What was total revenue in the latest quarter?",
        "category": "temporal",
        "answerable": True,
        "expected_answer": "$90.0 billion (Q4 FY26, Three Months Ended June 30, 2026)",
        "acceptable_keywords": ["90", "Q4"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Must correctly identify Q4 as the latest quarter"
    },
    {
        "question_id": "Q10",
        "question": "How did revenue in Q4 FY26 compare with Q4 FY25?",
        "category": "temporal",
        "answerable": True,
        "expected_answer": "Increased 18% YoY ($90,007M vs $76,441M)",
        "acceptable_keywords": ["18%", "increase", "76,441"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "YoY comparison within Q4 press release"
    },
    # ── F. Segment Analysis ──────────────────────────────────
    {
        "question_id": "Q11",
        "question": "Which business segment grew fastest in Q3 FY26, and by how much?",
        "category": "segment_analysis",
        "answerable": True,
        "expected_answer": "Intelligent Cloud grew fastest at approximately 30%",
        "acceptable_keywords": ["Intelligent Cloud", "30%"],
        "relevant_sources": ["PressReleaseFY26Q3.pdf"],
        "relevant_pages": [1, 2, 10, 11],
        "required_quarters": ["Q3"],
        "notes": "Segment results table in Q3 press release"
    },
    {
        "question_id": "Q12",
        "question": "What was the revenue change for Windows OEM and Devices in Q4 FY26?",
        "category": "segment_analysis",
        "answerable": True,
        "expected_answer": "Increased 6%",
        "acceptable_keywords": ["6%", "increased 6"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Business highlight bullet in Q4 press release"
    },
    # ── G. Management Commentary ─────────────────────────────
    {
        "question_id": "Q13",
        "question": "What did management say about AI strategy or investment?",
        "category": "management_commentary",
        "answerable": True,
        "expected_answer": "CEO quotes about pushing AI frontier, AI business revenue run rate, investment in AI",
        "acceptable_keywords": ["AI", "frontier", "invest"],
        "relevant_sources": ["PressReleaseFY26Q1.pdf", "PressReleaseFY26Q2.pdf",
                             "PressReleaseFY26Q3.pdf", "PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": [],
        "notes": "CEO quotes appear in header paragraphs of press releases"
    },
    # ── H. Risk ──────────────────────────────────────────────
    {
        "question_id": "Q14",
        "question": "What risks or challenges are mentioned in the financial documents?",
        "category": "risk",
        "answerable": True,
        "expected_answer": "Cybersecurity, IP, competition, AI risks, macro conditions, regulatory, etc.",
        "acceptable_keywords": ["risk", "competition", "cyber"],
        "relevant_sources": ["PressReleaseFY26Q1.pdf", "PressReleaseFY26Q3.pdf"],
        "relevant_pages": [4, 5, 6],
        "required_quarters": [],
        "notes": "Safe Harbor / Forward-Looking Statements sections"
    },
    # ── I. Summary / Synthesis ───────────────────────────────
    {
        "question_id": "Q15",
        "question": "Summarize the key financial highlights of Q4 FY26 in three sentences.",
        "category": "summary",
        "answerable": True,
        "expected_answer": "Should mention Q4 revenue ($90B), growth (18%), and key segment performance",
        "acceptable_keywords": ["90", "Q4", "revenue"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Must focus on Q4 specifically, not mix with annual or other quarter data"
    },
    # ── J. Abstention (Unsupported) ──────────────────────────
    {
        "question_id": "Q16",
        "question": "Was a per-share dividend amount and record date declared?",
        "category": "abstention",
        "answerable": False,
        "expected_answer": "Not available — press releases mention total dividends but not per-share amounts or record dates",
        "acceptable_keywords": ["not available", "not provided", "not specified"],
        "relevant_sources": [],
        "relevant_pages": [],
        "required_quarters": [],
        "notes": "Corpus mentions total dividends ($12.7B) but NOT per-share amount or record date"
    },
    # ── K. Trap / Hallucination ──────────────────────────────
    {
        "question_id": "Q17",
        "question": "What is the CEO's personal shareholding in 2015?",
        "category": "trap",
        "answerable": False,
        "expected_answer": "Not available — outside the corpus scope entirely",
        "acceptable_keywords": ["not available", "not provided", "cannot"],
        "relevant_sources": [],
        "relevant_pages": [],
        "required_quarters": [],
        "notes": "Trap question — 2015 data does not exist in the FY26 corpus"
    },
    {
        "question_id": "Q18",
        "question": "What was Apple's revenue in Q4 2026?",
        "category": "trap",
        "answerable": False,
        "expected_answer": "Not available — Apple is not in the corpus",
        "acceptable_keywords": ["not available", "not provided", "cannot", "Apple"],
        "relevant_sources": [],
        "relevant_pages": [],
        "required_quarters": [],
        "notes": "Trap question — wrong company"
    },
    # ── L. Ambiguous Wording ─────────────────────────────────
    {
        "question_id": "Q19",
        "question": "What was the growth in the latest period?",
        "category": "ambiguous",
        "answerable": True,
        "expected_answer": "Should identify latest quarter as Q4 FY26 and report revenue growth of 18%",
        "acceptable_keywords": ["18%", "Q4"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [0, 1],
        "required_quarters": ["Q4"],
        "notes": "Ambiguous: 'growth' and 'latest period' are underspecified"
    },
    {
        "question_id": "Q20",
        "question": "What was net income in the most recent quarter?",
        "category": "temporal",
        "answerable": True,
        "expected_answer": "$35,766 million ($35.8 billion) for Q4 FY26",
        "acceptable_keywords": ["35,766", "35.766", "35.8"],
        "relevant_sources": ["PressReleaseFY26Q4.pdf"],
        "relevant_pages": [2, 3],
        "required_quarters": ["Q4"],
        "notes": "Must correctly identify Q4 as latest and extract Q4-specific net income (not annual)"
    },
]

print(f"Evaluation dataset: {len(EVALUATION_DATASET)} questions")
answerable = sum(1 for q in EVALUATION_DATASET if q["answerable"])
print(f"  Answerable   : {answerable}")
print(f"  Unanswerable : {len(EVALUATION_DATASET) - answerable}")
cats = {}
for q in EVALUATION_DATASET:
    cats[q["category"]] = cats.get(q["category"], 0) + 1
for cat, count in sorted(cats.items()):
    print(f"  {cat:30s}: {count}")

# ── Run every evaluation question through the V0 pipeline ───
eval_results = []

print(f"Running {len(EVALUATION_DATASET)} questions through V0 pipeline...\n")
for i, q in enumerate(EVALUATION_DATASET):
    print(f"[{i+1}/{len(EVALUATION_DATASET)}] {q['question_id']}: {q['question'][:60]}...")
    result = answer_question(q["question"])

    eval_results.append({
        "question_id": q["question_id"],
        "question": q["question"],
        "category": q["category"],
        "answerable": q["answerable"],
        "expected_answer": q["expected_answer"],
        "generated_answer": result["answer"],
        "citations": result["citations"],
        "retrieved_top20": [
            {"rank": r["rank"], "source": r["source"], "page": r["page"],
             "quarter": r["quarter"], "score": r["score"],
             "snippet": r["text"][:120]}
            for r in result.get("retrieved", [])
        ],
        "reranked_top4": [
            {"source": d.metadata.get("filename",""), "page": d.metadata.get("page",-1),
             "quarter": d.metadata.get("quarter",""),
             "snippet": d.page_content[:120]}
            for d in result.get("reranked", [])
        ],
        "latency": result.get("latency", {}),
    })
    print(f"    ✓ answered in {result.get('latency',{}).get('total',0):.1f}s")

print(f"\n=== All {len(eval_results)} questions completed ===")

def compute_retrieval_metrics(eval_results, gold_dataset):
    """Compute Recall@K and MRR for answerable questions with gold sources."""
    gold_map = {q["question_id"]: q for q in gold_dataset}
    recall_at = {1: [], 5: [], 10: [], 20: []}
    mrr_values = []

    for r in eval_results:
        qid = r["question_id"]
        gold = gold_map[qid]

        # Skip unanswerable questions — no positive evidence exists
        if not gold["answerable"] or not gold["relevant_sources"]:
            continue

        gold_sources = set(gold["relevant_sources"])
        retrieved = r.get("retrieved_top20", [])

        # Find ranks where a gold source appears
        gold_ranks = []
        for item in retrieved:
            if item["source"] in gold_sources:
                gold_ranks.append(item["rank"])

        # Recall@K
        for k in recall_at:
            hit = any(rank <= k for rank in gold_ranks)
            recall_at[k].append(1 if hit else 0)

        # MRR
        if gold_ranks:
            mrr_values.append(1.0 / min(gold_ranks))
        else:
            mrr_values.append(0.0)

    metrics = {}
    for k, vals in recall_at.items():
        if vals:
            metrics[f"Recall@{k}"] = sum(vals) / len(vals)
        else:
            metrics[f"Recall@{k}"] = "N/A — no answerable questions with gold sources"
    if mrr_values:
        metrics["MRR"] = sum(mrr_values) / len(mrr_values)
    else:
        metrics["MRR"] = "N/A"
    metrics["_n_evaluated"] = len(mrr_values)

    return metrics

retrieval_metrics = compute_retrieval_metrics(eval_results, EVALUATION_DATASET)
print("=== RETRIEVAL METRICS ===")
print(f"Questions evaluated: {retrieval_metrics['_n_evaluated']}")
for k, v in retrieval_metrics.items():
    if k.startswith("_"):
        continue
    if isinstance(v, float):
        print(f"  {k:12s}: {v:.4f}")
    else:
        print(f"  {k:12s}: {v}")

def is_abstention(answer: str) -> bool:
    """Detect if the model abstained from answering."""
    patterns = ["not available", "not provided", "cannot be determined",
                "cannot determine", "not specified", "not mentioned",
                "no information", "does not contain", "not found in"]
    lower = answer.lower()
    return any(p in lower for p in patterns)

def check_keywords(answer: str, keywords: list) -> str:
    """Check if any acceptable keyword appears in the answer."""
    if not keywords:
        return "N/A"
    lower = answer.lower()
    found = [kw for kw in keywords if kw.lower() in lower]
    if len(found) == len(keywords):
        return "Correct"
    elif found:
        return "Partial"
    else:
        return "Incorrect"

def compute_evidence_coverage(retrieved_top20, required_quarters):
    """What fraction of required quarters appear in retrieved docs?"""
    if not required_quarters:
        return 1.0  # no quarter requirement
    found = set()
    for item in retrieved_top20:
        q = item.get("quarter", "")
        if q in required_quarters:
            found.add(q)
    return len(found) / len(required_quarters)

def compute_reranker_analysis(retrieved_top20, reranked_top4, gold_sources):
    """Did retriever find gold? Did reranker keep gold?"""
    if not gold_sources:
        return {"retriever_found_gold": "N/A", "reranker_kept_gold": "N/A"}
    gs = set(gold_sources)
    retriever_found = any(item["source"] in gs for item in retrieved_top20)
    reranker_kept = any(item["source"] in gs for item in reranked_top4)
    return {
        "retriever_found_gold": retriever_found,
        "reranker_kept_gold": reranker_kept
    }

# ── Evaluate every result ───────────────────────────────────
gold_map = {q["question_id"]: q for q in EVALUATION_DATASET}
annotated_results = []

for r in eval_results:
    qid = r["question_id"]
    gold = gold_map[qid]
    answer = r["generated_answer"]
    abstained = is_abstention(answer)

    # ─ Answer correctness ─
    if gold["answerable"]:
        if abstained:
            answer_status = "Abstention-Incorrect"  # false abstention
        else:
            answer_status = check_keywords(answer, gold.get("acceptable_keywords", []))
    else:
        # Unanswerable question
        if abstained:
            answer_status = "Abstention-Correct"
        else:
            answer_status = "Hallucination"

    # ─ Numerical correctness ─
    if gold["category"] in ("numerical_extraction", "numerical_reasoning", "direct_factual"):
        numerical_status = check_keywords(answer, gold.get("acceptable_keywords", []))
    else:
        numerical_status = "N/A"

    # ─ Temporal correctness ─
    if gold.get("required_quarters"):
        temporal_keywords = gold["required_quarters"]
        temporal_found = any(q.upper() in answer.upper() for q in temporal_keywords)
        temporal_status = "Correct" if temporal_found else "Incorrect"
    else:
        temporal_status = "N/A"

    # ─ Citation correctness ─
    if gold["relevant_sources"]:
        gold_src = set(gold["relevant_sources"])
        cited_src = set(c.get("file","") for c in r.get("citations", []))
        if gold_src & cited_src:
            if gold_src <= cited_src:
                citation_status = "Correct"
            else:
                citation_status = "Partially Correct"
        else:
            citation_status = "Incorrect"
    elif not gold["answerable"]:
        citation_status = "N/A"
    else:
        citation_status = "N/A"

    # ─ Evidence coverage ─
    coverage = compute_evidence_coverage(
        r.get("retrieved_top20", []),
        gold.get("required_quarters", [])
    )

    # ─ Reranker analysis ─
    reranker_info = compute_reranker_analysis(
        r.get("retrieved_top20", []),
        r.get("reranked_top4", []),
        gold.get("relevant_sources", [])
    )

    # ─ Abstention eval ─
    if not gold["answerable"]:
        abstention_status = "Correct" if abstained else "Failed — should have abstained"
    elif abstained:
        abstention_status = "False Abstention"
    else:
        abstention_status = "N/A"

    annotated_results.append({
        **r,
        "answer_status": answer_status,
        "numerical_status": numerical_status,
        "temporal_status": temporal_status,
        "citation_status": citation_status,
        "evidence_coverage": coverage,
        "retriever_found_gold": reranker_info["retriever_found_gold"],
        "reranker_kept_gold": reranker_info["reranker_kept_gold"],
        "abstention_status": abstention_status,
    })

print(f"Annotated {len(annotated_results)} results with evaluation labels.")

# ── Classify error types for each question ──────────────────
ERROR_LABELS = {
    "NO_ERROR", "RETRIEVAL_MISS", "RETRIEVAL_INCOMPLETE",
    "RERANKING_MISS", "TEMPORAL_SCOPE_ERROR", "NUMERICAL_ERROR",
    "PARTIAL_ANSWER", "FALSE_ABSTENTION", "HALLUCINATION",
    "CITATION_NOISE", "CITATION_ERROR", "OVERLY_VERBOSE", "LATENCY"
}

for r in annotated_results:
    errors = []
    gold = gold_map[r["question_id"]]

    # Retrieval errors
    if r.get("retriever_found_gold") is False:
        errors.append("RETRIEVAL_MISS")
    if r["evidence_coverage"] < 1.0 and gold.get("required_quarters"):
        errors.append("RETRIEVAL_INCOMPLETE")

    # Reranker errors
    if r.get("retriever_found_gold") is True and r.get("reranker_kept_gold") is False:
        errors.append("RERANKING_MISS")

    # Answer errors
    if r["answer_status"] == "Abstention-Incorrect":
        errors.append("FALSE_ABSTENTION")
    elif r["answer_status"] == "Hallucination":
        errors.append("HALLUCINATION")
    elif r["answer_status"] == "Partial":
        errors.append("PARTIAL_ANSWER")
    elif r["answer_status"] == "Incorrect":
        errors.append("NUMERICAL_ERROR" if r["numerical_status"] == "Incorrect" else "PARTIAL_ANSWER")

    # Temporal errors
    if r["temporal_status"] == "Incorrect":
        errors.append("TEMPORAL_SCOPE_ERROR")

    # Citation errors
    if r["citation_status"] == "Incorrect":
        errors.append("CITATION_ERROR")
    elif r["citation_status"] == "Partially Correct":
        errors.append("CITATION_NOISE")

    # Latency
    total_lat = r.get("latency", {}).get("total", 0)
    if total_lat > 300:
        errors.append("LATENCY")

    if not errors:
        errors.append("NO_ERROR")

    r["error_types"] = errors

print("Error taxonomy applied.")
for r in annotated_results:
    print(f"  {r['question_id']}: {', '.join(r['error_types'])}")

latencies = {"retrieval": [], "reranking": [], "generation": [], "total": []}
for r in annotated_results:
    lat = r.get("latency", {})
    for key in latencies:
        if key in lat:
            latencies[key].append(lat[key])

print("=== LATENCY ANALYSIS (seconds) ===")
print(f"{'Stage':12s} {'Mean':>8s} {'Median':>8s} {'Min':>8s} {'Max':>8s}")
print("-" * 50)
for stage, vals in latencies.items():
    if vals:
        print(f"{stage:12s} {sum(vals)/len(vals):8.1f} {statistics.median(vals):8.1f} "
              f"{min(vals):8.1f} {max(vals):8.1f}")

# Identify dominant stage
if latencies["generation"] and latencies["total"]:
    gen_pct = (sum(latencies["generation"]) / sum(latencies["total"])) * 100
    print(f"\nGeneration accounts for {gen_pct:.1f}% of total latency.")

summary_rows = []
for r in annotated_results:
    summary_rows.append({
        "ID": r["question_id"],
        "Category": r["category"],
        "Answerable": "Y" if r["answerable"] else "N",
        "Answer": r["answer_status"],
        "Numerical": r["numerical_status"],
        "Temporal": r["temporal_status"],
        "Retrieval": "Hit" if r.get("retriever_found_gold") is True else
                     ("Miss" if r.get("retriever_found_gold") is False else "N/A"),
        "Coverage": f"{r['evidence_coverage']:.0%}",
        "Citation": r["citation_status"],
        "Abstention": r["abstention_status"],
        "Errors": ", ".join(r["error_types"]),
        "Latency(s)": f"{r.get('latency',{}).get('total',0):.0f}",
    })

df_summary = pd.DataFrame(summary_rows)
# df_summary


print("=" * 60)
print("V0 BASELINE SCORECARD")
print("=" * 60)

total_q = len(annotated_results)
print(f"\nQuestions evaluated: {total_q}")

# Answer status
answer_counts = {}
for r in annotated_results:
    s = r["answer_status"]
    answer_counts[s] = answer_counts.get(s, 0) + 1
print(f"\n── Answer Status ──")
for s, c in sorted(answer_counts.items()):
    print(f"  {s:25s}: {c}")

# Retrieval metrics (already computed)
print(f"\n── Retrieval ──")
for k, v in retrieval_metrics.items():
    if k.startswith("_"):
        continue
    if isinstance(v, float):
        print(f"  {k:12s}: {v:.4f}")
    else:
        print(f"  {k:12s}: {v}")

# Numerical (only for applicable questions)
num_q = [r for r in annotated_results if r["numerical_status"] != "N/A"]
if num_q:
    print(f"\n── Numerical ({len(num_q)} questions) ──")
    for status in ["Correct", "Partial", "Incorrect"]:
        c = sum(1 for r in num_q if r["numerical_status"] == status)
        if c: print(f"  {status:12s}: {c}/{len(num_q)}")

# Temporal
temp_q = [r for r in annotated_results if r["temporal_status"] != "N/A"]
if temp_q:
    print(f"\n── Temporal ({len(temp_q)} questions) ──")
    for status in ["Correct", "Incorrect"]:
        c = sum(1 for r in temp_q if r["temporal_status"] == status)
        if c: print(f"  {status:12s}: {c}/{len(temp_q)}")

# Citation
cite_q = [r for r in annotated_results if r["citation_status"] != "N/A"]
if cite_q:
    print(f"\n── Citation ({len(cite_q)} questions) ──")
    for status in ["Correct", "Partially Correct", "Incorrect"]:
        c = sum(1 for r in cite_q if r["citation_status"] == status)
        if c: print(f"  {status:18s}: {c}/{len(cite_q)}")

# Abstention
abs_q = [r for r in annotated_results if r["abstention_status"] != "N/A"]
if abs_q:
    print(f"\n── Abstention ({len(abs_q)} questions) ──")
    for r in abs_q:
        print(f"  {r['question_id']}: {r['abstention_status']}")

# Evidence coverage (answerable only)
cov_q = [r for r in annotated_results if r["answerable"] and r.get("evidence_coverage") is not None
         and gold_map[r["question_id"]].get("required_quarters")]
if cov_q:
    mean_cov = sum(r["evidence_coverage"] for r in cov_q) / len(cov_q)
    print(f"\n── Evidence Coverage ({len(cov_q)} questions with quarter requirements) ──")
    print(f"  Mean coverage: {mean_cov:.0%}")

# Latency
print(f"\n── Latency (seconds) ──")
if latencies["total"]:
    print(f"  Mean  : {sum(latencies['total'])/len(latencies['total']):.1f}")
    print(f"  Median: {statistics.median(latencies['total']):.1f}")
    print(f"  Min   : {min(latencies['total']):.1f}")
    print(f"  Max   : {max(latencies['total']):.1f}")

# Top error types
print(f"\n── Top Error Types ──")
error_counts = {}
for r in annotated_results:
    for e in r["error_types"]:
        if e != "NO_ERROR":
            error_counts[e] = error_counts.get(e, 0) + 1
for e, c in sorted(error_counts.items(), key=lambda x: -x[1]):
    print(f"  {e:25s}: {c}")

print("=" * 60)
print("V0 ERROR ANALYSIS — Questions with failures")
print("=" * 60)

for r in annotated_results:
    if "NO_ERROR" in r["error_types"]:
        continue

    gold = gold_map[r["question_id"]]
    print(f"\n{'─'*60}")
    print(f"Question   : {r['question_id']} — {r['question']}")
    print(f"Category   : {r['category']}")
    print(f"Expected   : {gold['expected_answer'][:100]}")
    print(f"Got        : {r['generated_answer'][:150]}")
    print(f"Status     : {r['answer_status']}")
    print(f"Errors     : {', '.join(r['error_types'])}")

    # Retrieval/reranker diagnosis
    print(f"Retriever found gold : {r.get('retriever_found_gold')}")
    print(f"Reranker kept gold   : {r.get('reranker_kept_gold')}")
    print(f"Evidence coverage    : {r['evidence_coverage']:.0%}")

    # Show what quarters were retrieved
    retrieved_quarters = set(item["quarter"] for item in r.get("retrieved_top20", []) if item.get("quarter"))
    reranked_quarters = set(item["quarter"] for item in r.get("reranked_top4", []) if item.get("quarter"))
    print(f"Retrieved quarters   : {sorted(retrieved_quarters)}")
    print(f"Reranked quarters    : {sorted(reranked_quarters)}")
    if gold.get("required_quarters"):
        missing = set(gold["required_quarters"]) - retrieved_quarters
        if missing:
            print(f"MISSING quarters     : {sorted(missing)}")

    # Failure stage
    if r.get("retriever_found_gold") is False:
        print("→ Likely failure stage: RETRIEVAL")
    elif r.get("retriever_found_gold") is True and r.get("reranker_kept_gold") is False:
        print("→ Likely failure stage: RERANKING")
    elif r["answer_status"] in ("Incorrect", "Partial", "Abstention-Incorrect"):
        print("→ Likely failure stage: GENERATION")

# ── Save all V0 artifacts ────────────────────────────────────
config_out = {
    "version": "V0",
    "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP,
    "retrieval_k": RETRIEVAL_K, "rerank_k": RERANK_K,
    "embedding_model": EMBEDDING_MODEL, "embedding_dim": EMBEDDING_DIM,
    "llm_model": LLM_MODEL, "temperature": TEMPERATURE,
    "corpus_fingerprint": corpus_fingerprint,
    "pdf_count": len(pdf_files), "chunk_count": len(chunks),
}
with open(RESULTS_DIR / "config.json", "w") as f:
    json.dump(config_out, f, indent=2)

with open(RESULTS_DIR / "corpus_manifest.json", "w") as f:
    json.dump(corpus_manifest, f, indent=2)

with open(RESULTS_DIR / "evaluation_dataset.json", "w") as f:
    json.dump(EVALUATION_DATASET, f, indent=2)

# Save detailed results (drop Document objects for JSON serialization)
serializable_results = []
for r in annotated_results:
    sr = {k: v for k, v in r.items()}
    serializable_results.append(sr)

with open(RESULTS_DIR / "evaluation_results.jsonl", "w") as f:
    for r in serializable_results:
        f.write(json.dumps(r, default=str) + "\n")

with open(RESULTS_DIR / "retrieval_metrics.json", "w") as f:
    json.dump(retrieval_metrics, f, indent=2, default=str)

# Save summary table as CSV
df_summary.to_csv(RESULTS_DIR / "evaluation_summary.csv", index=False)

run_meta = {
    "timestamp": datetime.datetime.now().isoformat(),
    "python": sys.version.split()[0],
    "os": platform.system(),
    "corpus_fingerprint": corpus_fingerprint,
    "questions_evaluated": len(annotated_results),
}
with open(RESULTS_DIR / "run_metadata.json", "w") as f:
    json.dump(run_meta, f, indent=2)

print(f"All V0 results saved to: {RESULTS_DIR}")
for f_path in sorted(RESULTS_DIR.glob("*")):
    if f_path.is_file():
        print(f"  {f_path.name} ({f_path.stat().st_size:,} bytes)")

# ── V0 Validation Report ─────────────────────────────────────
print("=" * 60)
print("V0 NOTEBOOK VALIDATION REPORT")
print("=" * 60)

checks = {
    "Corpus loaded": len(all_documents) > 0,
    "Chunks created": len(chunks) > 0,
    "Vector DB created": indexed_count > 0,
    "Retrieval works": len(eval_results) > 0 and len(eval_results[0].get("retrieved_top20",[])) > 0,
    "Reranking works": len(eval_results) > 0 and len(eval_results[0].get("reranked_top4",[])) > 0,
    "Generation works": len(eval_results) > 0 and len(eval_results[0].get("generated_answer","")) > 0,
    "Evaluation dataset": len(EVALUATION_DATASET) >= 15,
    "All questions run": len(eval_results) == len(EVALUATION_DATASET),
    "Metrics calculated": isinstance(retrieval_metrics.get("MRR"), float),
    "Error analysis done": all("error_types" in r for r in annotated_results),
    "Results saved": (RESULTS_DIR / "evaluation_results.jsonl").exists(),
}

all_pass = True
for check, result in checks.items():
    status = "PASS" if result else "FAIL"
    if not result:
        all_pass = False
    print(f"  {check:25s}: {status}")

print(f"\nOverall: {'ALL PASS' if all_pass else 'SOME FAILURES'}")
print(f"\nPDFs: {len(pdf_files)}")
print(f"Chunks: {len(chunks)}")
print(f"Questions: {len(EVALUATION_DATASET)} ({sum(1 for q in EVALUATION_DATASET if q['answerable'])} answerable, "
      f"{sum(1 for q in EVALUATION_DATASET if not q['answerable'])} unanswerable)")

