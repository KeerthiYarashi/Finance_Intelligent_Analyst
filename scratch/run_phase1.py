import sys
import os
import importlib.util
import pprint

V0_CONFIG = {
    "corpus": "Microsoft financial documents",
    "loader": "PyPDFLoader",
    "chunking": {
        "method": "RecursiveCharacterTextSplitter",
        "chunk_size": 1200,
        "chunk_overlap": 200,
    },
    "embedding": {
        "model": "BAAI/bge-small-en-v1.5",
        "provider": "local",
        "dimension": 384,
    },
    "vector_store": {
        "type": "ChromaDB",
    },
    "retrieval": {
        "initial_k": 20,
    },
    "reranking": {
        "method": "FlashRank",
        "top_k": 4,
    },
    "generation": {
        "provider": "Ollama",
        "model": "qwen3:8b",
        "temperature": 0,
    },
    "orchestration": {
        "framework": "LangGraph",
    },
    "answer_policy": {
        "closed_world": True,
        "allow_web_search": False,
        "abstain_when_unsupported": True,
    },
}

print("=== V0 RESEARCH CONFIGURATION ===\n")
pprint.pprint(V0_CONFIG)

print("\n=== RUNTIME VERIFICATION ===\n")

print(f"Python version: {sys.version.split()[0]}")
print(f"OS: {os.name} ({sys.platform})")

assert sys.version_info.major == 3, "Python 3 is required"

in_venv = sys.prefix != sys.base_prefix
print(f"Virtual environment active: {in_venv}\n")
assert in_venv, "Must run inside the project virtual environment!"

required_packages = [
    "langchain", "langchain_community", "langgraph", 
    "chromadb", "fastembed", "langchain_ollama", "flashrank", "pypdf"
]
missing = []
for pkg in required_packages:
    if importlib.util.find_spec(pkg) is None:
        missing.append(pkg)
        print(f"[❌] {pkg} is MISSING")
    else:
        print(f"[✅] {pkg}")
assert not missing, f"Missing required packages: {missing}"

print("\n=== DEPENDENCIES PASSED ===")
