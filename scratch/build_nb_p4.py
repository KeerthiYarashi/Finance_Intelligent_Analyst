import json

notebook = {
    "cells": [],
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "name": "python"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 4
}

def add_markdown(source):
    notebook["cells"].append({"cell_type": "markdown", "metadata": {}, "source": source})

def add_code(source):
    notebook["cells"].append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source})

# ==========================================
# PHASE 1
# ==========================================

add_markdown([
    "# V0 — Finance RAG Research Baseline\n",
    "\n",
    "Reproducible closed-world financial question answering baseline using:\n",
    "\n",
    "- PyPDFLoader\n",
    "- RecursiveCharacterTextSplitter\n",
    "- BGE-small-en-v1.5\n",
    "- ChromaDB\n",
    "- FlashRank\n",
    "- LangGraph\n",
    "- Ollama Qwen3-8B\n",
    "\n",
    "V0 establishes the control baseline for future research interventions."
])

add_markdown(["## SECTION 2 — RESEARCH CONFIGURATION"])
add_code([
    "import os\n",
    "from pathlib import Path\n",
    "\n",
    "V0_CONFIG = {\n",
    "    \"corpus\": \"Microsoft financial documents\",\n",
    "    \"loader\": \"PyPDFLoader\",\n",
    "    \"chunking\": {\n",
    "        \"method\": \"RecursiveCharacterTextSplitter\",\n",
    "        \"chunk_size\": 1200,\n",
    "        \"chunk_overlap\": 200,\n",
    "    },\n",
    "    \"embedding\": {\n",
    "        \"model\": \"BAAI/bge-small-en-v1.5\",\n",
    "        \"provider\": \"local\",\n",
    "        \"dimension\": 384,\n",
    "    },\n",
    "    \"vector_store\": {\n",
    "        \"type\": \"ChromaDB\",\n",
    "    },\n",
    "    \"retrieval\": {\n",
    "        \"initial_k\": 20,\n",
    "    },\n",
    "    \"reranking\": {\n",
    "        \"method\": \"FlashRank\",\n",
    "        \"top_k\": 4,\n",
    "    },\n",
    "    \"generation\": {\n",
    "        \"provider\": \"Ollama\",\n",
    "        \"model\": \"qwen3:8b\",\n",
    "        \"temperature\": 0,\n",
    "    },\n",
    "    \"orchestration\": {\n",
    "        \"framework\": \"LangGraph\",\n",
    "    },\n",
    "    \"answer_policy\": {\n",
    "        \"closed_world\": True,\n",
    "        \"allow_web_search\": False,\n",
    "        \"abstain_when_unsupported\": True,\n",
    "    },\n",
    "}\n",
    "\n",
    "current_dir = Path.cwd()\n",
    "if current_dir.name == \"notebooks\":\n",
    "    PROJECT_ROOT = current_dir.parent\n",
    "else:\n",
    "    PROJECT_ROOT = current_dir\n",
    "\n",
    "DATA_DIR = PROJECT_ROOT / \"finance-rag\" / \"data\"\n",
    "V0_CHROMA_DIR = PROJECT_ROOT / \"chroma_db_v0\"\n",
    "RESULTS_DIR = PROJECT_ROOT / \"results\" / \"v0\"\n",
    "\n",
    "print(\"Project Root:\", PROJECT_ROOT)\n",
    "print(\"Data Dir:    \", DATA_DIR)\n",
    "print(\"Chroma Dir:  \", V0_CHROMA_DIR)\n"
])

add_markdown(["## SECTION 3 — IMPORTS\nImport the libraries actually required by the RAG implementation."])
add_code([
    "import os\n",
    "import json\n",
    "import hashlib\n",
    "import platform\n",
    "import sys\n",
    "import time\n",
    "import pathlib\n",
    "import datetime\n",
    "import importlib.metadata\n",
    "import re\n",
    "import shutil\n",
    "\n",
    "from langchain_community.document_loaders import PyPDFLoader\n",
    "from langchain_text_splitters import RecursiveCharacterTextSplitter\n",
    "from langchain_community.embeddings.fastembed import FastEmbedEmbeddings\n",
    "from langchain_community.vectorstores import Chroma\n",
    "from langchain_community.document_compressors.flashrank_rerank import FlashrankRerank\n",
    "\n",
    "from langchain_ollama import ChatOllama\n",
    "from langgraph.graph import StateGraph, START, END\n",
    "from langchain_core.documents import Document\n",
    "from typing import TypedDict, List, Dict, Any\n"
])

add_markdown(["## SECTION 4 — RUNTIME INFORMATION\nRecord the environment info for reproducibility."])
add_code([
    "print(\"=== RUNTIME INFORMATION ===\\n\")\n",
    "print(f\"Python version: {sys.version.split()[0]}\")\n",
    "print(f\"OS: {platform.system()} {platform.release()}\")\n",
    "\n",
    "packages = [\"langchain\", \"langgraph\", \"chromadb\", \"fastembed\", \"flashrank\", \"pypdf\"]\n",
    "for pkg in packages:\n",
    "    try:\n",
    "        version = importlib.metadata.version(pkg)\n",
    "        print(f\"{pkg}: {version}\")\n",
    "    except importlib.metadata.PackageNotFoundError:\n",
    "        print(f\"{pkg}: MISSING\")\n"
])

# ==========================================
# PHASE 2
# ==========================================

add_markdown(["## SECTION 5 — CORPUS DISCOVERY\nDiscover actual PDFs in the data directory and generate deterministic fingerprint."])
add_code([
    "pdf_files = sorted(list(DATA_DIR.glob('*.pdf')))\n",
    "corpus_manifest = []\n",
    "\n",
    "for pdf_path in pdf_files:\n",
    "    size_bytes = pdf_path.stat().st_size\n",
    "    with open(pdf_path, 'rb') as f:\n",
    "        file_hash = hashlib.sha256(f.read()).hexdigest()\n",
    "    \n",
    "    corpus_manifest.append({\n",
    "        \"filename\": pdf_path.name,\n",
    "        \"relative_path\": str(pdf_path.relative_to(PROJECT_ROOT)),\n",
    "        \"size_bytes\": size_bytes,\n",
    "        \"sha256\": file_hash\n",
    "    })\n",
    "\n",
    "manifest_json = json.dumps(corpus_manifest, sort_keys=True)\n",
    "corpus_fingerprint = hashlib.sha256(manifest_json.encode('utf-8')).hexdigest()\n",
    "\n",
    "print(f\"Discovered {len(corpus_manifest)} PDFs.\")\n",
    "print(f\"Corpus Fingerprint: {corpus_fingerprint}\")\n"
])

add_markdown(["## SECTION 6 — DOCUMENT LOADING\nActually load the PDFs inside the notebook and preserve source metadata."])
add_code([
    "all_documents = []\n",
    "empty_docs = 0\n",
    "\n",
    "for pdf_path in pdf_files:\n",
    "    loader = PyPDFLoader(str(pdf_path))\n",
    "    docs = loader.load()\n",
    "    \n",
    "    for doc in docs:\n",
    "        if not doc.page_content.strip():\n",
    "            empty_docs += 1\n",
    "            \n",
    "        filename = os.path.basename(doc.metadata.get(\"source\", \"\"))\n",
    "        match = re.search(r'FY(\\d+)(Q\\d)', filename)\n",
    "        if match:\n",
    "            doc.metadata[\"year\"] = int(\"20\" + match.group(1))\n",
    "            doc.metadata[\"quarter\"] = match.group(2)\n",
    "            \n",
    "    all_documents.extend(docs)\n",
    "\n",
    "print(f\"Loaded {len(all_documents)} pages/documents in total.\")\n"
])

add_markdown(["## SECTION 7 — CHUNKING\nChunk the loaded documents inside the notebook."])
add_code([
    "text_splitter = RecursiveCharacterTextSplitter(\n",
    "    chunk_size=V0_CONFIG[\"chunking\"][\"chunk_size\"],\n",
    "    chunk_overlap=V0_CONFIG[\"chunking\"][\"chunk_overlap\"],\n",
    "    length_function=len\n",
    ")\n",
    "\n",
    "chunks = text_splitter.split_documents(all_documents)\n",
    "\n",
    "chunk_lengths = [len(c.page_content) for c in chunks]\n",
    "print(f\"Total chunks: {len(chunks)}\")\n",
    "print(f\"Average length: {sum(chunk_lengths)/len(chunk_lengths):.1f}\")\n",
    "print(f\"Min length: {min(chunk_lengths)}\")\n",
    "print(f\"Max length: {max(chunk_lengths)}\")\n"
])

# ==========================================
# PHASE 3
# ==========================================

add_markdown(["## SECTION 8 — BGE EMBEDDINGS\nInstantiate the actual V0 embedding model."])
add_code([
    "embedding_model = FastEmbedEmbeddings(\n",
    "    model_name=V0_CONFIG[\"embedding\"][\"model\"]\n",
    ")\n",
    "\n",
    "test_vector = embedding_model.embed_query(\"Revenue growth test\")\n",
    "print(f\"Model: {V0_CONFIG['embedding']['model']}\")\n",
    "print(f\"Vector dimension: {len(test_vector)}\")\n",
    "assert len(test_vector) == V0_CONFIG[\"embedding\"][\"dimension\"], \"Dimension mismatch!\"\n"
])

add_markdown(["## SECTION 9 — CREATE A CLEAN V0 CHROMA INDEX\nBuild the vector store directly without reusing the application's chroma_db."])
add_code([
    "if V0_CHROMA_DIR.exists():\n",
    "    print(f\"Removing existing V0 DB at {V0_CHROMA_DIR} for a clean build...\")\n",
    "    shutil.rmtree(V0_CHROMA_DIR)\n",
    "\n",
    "print(\"Building V0 ChromaDB index...\")\n",
    "vectorstore = Chroma.from_documents(\n",
    "    documents=chunks,\n",
    "    embedding=embedding_model,\n",
    "    persist_directory=str(V0_CHROMA_DIR)\n",
    ")\n",
    "\n",
    "print(f\"Indexed {vectorstore._collection.count()} chunks.\")\n"
])

# ==========================================
# PHASE 4
# ==========================================

add_markdown(["## SECTION 10 — RETRIEVER\nCreate the V0 retriever from the V0 Chroma index."])
add_code([
    "initial_k = V0_CONFIG[\"retrieval\"][\"initial_k\"]\n",
    "retriever = vectorstore.as_retriever(search_kwargs={\"k\": initial_k})\n",
    "\n",
    "sample_question = \"What was Microsoft's revenue in Q4 FY26?\"\n",
    "retrieved_docs = retriever.invoke(sample_question)\n",
    "\n",
    "print(f\"Question: {sample_question}\")\n",
    "print(f\"Retrieved {len(retrieved_docs)} documents.\")\n"
])

add_markdown(["## SECTION 11 — FLASHRANK RERANKING\nImplement the actual FlashRank reranking inside the notebook."])
add_code([
    "top_k = V0_CONFIG[\"reranking\"][\"top_k\"]\n",
    "\n",
    "compressor = FlashrankRerank(top_n=top_k)\n",
    "\n",
    "reranked_docs = compressor.compress_documents(documents=retrieved_docs, query=sample_question)\n",
    "\n",
    "print(f\"Reranked down to {len(reranked_docs)} documents.\")\n",
    "for i, doc in enumerate(reranked_docs):\n",
    "    print(f\"\\n[Rank {i+1}] Source: {os.path.basename(doc.metadata.get('source', ''))} | Page: {doc.metadata.get('page')}\")\n",
    "    print(f\"Snippet: {doc.page_content[:150]}...\")\n"
])


with open("d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb", "w", encoding="utf-8") as f:
    json.dump(notebook, f, indent=4)
