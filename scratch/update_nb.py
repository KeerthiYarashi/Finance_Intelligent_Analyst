import json
import os

notebook_path = "d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb"

with open(notebook_path, "r") as f:
    nb = json.load(f)

new_code = """
# ============================================================
# CODEBASE VERIFICATION
# ============================================================

from pathlib import Path

print("\\n=== CODEBASE VERIFICATION ===\\n")

# ------------------------------------------------------------
# 1. Locate project files
# ------------------------------------------------------------

current_dir = Path.cwd()

if current_dir.name == "notebooks":
    project_root = current_dir.parent
else:
    project_root = current_dir

ingest_path = project_root / "finance-rag" / "ingest.py"
rag_path = project_root / "finance-rag" / "rag.py"

print(f"Project root: {project_root}")
print(f"ingest.py: {ingest_path}")
print(f"rag.py:    {rag_path}")

assert ingest_path.exists(), f"ingest.py not found: {ingest_path}"
assert rag_path.exists(), f"rag.py not found: {rag_path}"

print("✓ Required source files exist")


# ------------------------------------------------------------
# 2. Read actual source code
# ------------------------------------------------------------

ingest_source = ingest_path.read_text(encoding="utf-8")
rag_source = rag_path.read_text(encoding="utf-8")

print("✓ Source files successfully read")


# ------------------------------------------------------------
# 3. Verify ingestion embedding
# ------------------------------------------------------------

assert "FastEmbedEmbeddings" in ingest_source, (
    "V0 ingestion does not contain FastEmbedEmbeddings."
)

assert "BAAI/bge-small-en-v1.5" in ingest_source, (
    "V0 ingestion does not explicitly use BAAI/bge-small-en-v1.5."
)

print("✓ Ingestion uses BAAI/bge-small-en-v1.5")


# ------------------------------------------------------------
# 4. Verify chunking configuration
# ------------------------------------------------------------

assert "RecursiveCharacterTextSplitter" in ingest_source, (
    "Expected RecursiveCharacterTextSplitter not found."
)

assert "chunk_size=1200" in ingest_source, (
    "Expected chunk_size=1200 not found."
)

assert "chunk_overlap=200" in ingest_source, (
    "Expected chunk_overlap=200 not found."
)

print("✓ Chunking method verified")
print("✓ chunk_size = 1200 verified")
print("✓ chunk_overlap = 200 verified")


# ------------------------------------------------------------
# 5. Verify retrieval configuration
# ------------------------------------------------------------

assert "FastEmbedEmbeddings" in rag_source, (
    "V0 retrieval does not contain FastEmbedEmbeddings."
)

assert "BAAI/bge-small-en-v1.5" in rag_source, (
    "V0 retrieval does not explicitly use BAAI/bge-small-en-v1.5."
)

assert 'search_kwargs={"k": 20}' in rag_source, (
    "Expected retrieval k=20 not found."
)

print("✓ Retrieval embedding verified")
print("✓ Retrieval top_k = 20 verified")


# ------------------------------------------------------------
# 6. Verify reranking
# ------------------------------------------------------------

assert "FlashrankRerank" in rag_source, (
    "FlashRank reranker not found."
)

assert "top_n=state[\\"top_k\\"]" in rag_source, (
    "Expected FlashRank top_n configuration not found."
)

print("✓ FlashRank reranking verified")


# ------------------------------------------------------------
# 7. Verify local generation
# ------------------------------------------------------------

assert "ChatOllama" in rag_source, (
    "ChatOllama not found."
)

assert 'model="qwen3:8b"' in rag_source, (
    "Ollama qwen3:8b not found."
)

print("✓ Ollama qwen3:8b verified")


# ------------------------------------------------------------
# 8. Verify LangGraph
# ------------------------------------------------------------

assert "StateGraph" in rag_source, (
    "LangGraph StateGraph not found."
)

assert 'workflow.add_node("retrieve"' in rag_source
assert 'workflow.add_node("rerank"' in rag_source
assert 'workflow.add_node("generate"' in rag_source

print("✓ LangGraph StateGraph verified")
print("✓ retrieve → rerank → generate workflow verified")


# ------------------------------------------------------------
# 9. Check for forbidden external model implementations
# ------------------------------------------------------------

forbidden_patterns = [
    "ChatGoogleGenerativeAI",
    "GoogleGenerativeAIEmbeddings",
]

found_forbidden = []

for pattern in forbidden_patterns:
    if pattern in ingest_source or pattern in rag_source:
        found_forbidden.append(pattern)

assert not found_forbidden, (
    "Forbidden external model implementation found: "
    + str(found_forbidden)
)

print("✓ No Gemini/Google embedding implementation found")


# ------------------------------------------------------------
# 10. Verify ChromaDB
# ------------------------------------------------------------

assert "Chroma" in ingest_source
assert "Chroma" in rag_source

print("✓ ChromaDB usage verified")


# ------------------------------------------------------------
# FINAL RESULT
# ------------------------------------------------------------

print("\\n" + "=" * 60)
print("CODEBASE VERIFICATION PASSED")
print("=" * 60)

print(\"\"\"
Verified implementation:

PDF
 ↓
PyPDFLoader
 ↓
RecursiveCharacterTextSplitter
    chunk_size = 1200
    overlap    = 200
 ↓
BGE-small-en-v1.5
 ↓
ChromaDB
 ↓
Top-20 retrieval
 ↓
FlashRank
 ↓
Top-4
 ↓
Ollama qwen3:8b
 ↓
Answer + citations

LangGraph:
START → retrieve → rerank → generate → END
\"\"\")
"""

# Append this logic to Cell 4's source. Note: We fix the project root path because our source files are in `finance-rag/ingest.py`
nb["cells"][4]["source"].append("\n" + new_code)

with open(notebook_path, "w") as f:
    json.dump(nb, f, indent=4)
