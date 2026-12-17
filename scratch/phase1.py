import json
import os

notebook = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Finance RAG — V0 Research-Control Baseline\n",
                "\n",
                "This notebook implements the complete V0 Finance RAG pipeline\n",
                "independently from the application layer.\n",
                "\n",
                "V0 is the frozen research-control baseline used for comparison\n",
                "against later experimental interventions.\n",
                "\n",
                "The pipeline uses:\n",
                "\n",
                "- PyPDFLoader\n",
                "- RecursiveCharacterTextSplitter\n",
                "- BAAI/bge-small-en-v1.5\n",
                "- ChromaDB\n",
                "- Top-20 retrieval\n",
                "- FlashRank top-4 reranking\n",
                "- Ollama qwen3:8b\n",
                "- LangGraph orchestration\n",
                "\n",
                "V0 operates in a closed-world setting and does not use web search\n",
                "or external knowledge retrieval."
            ]
        },
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "## 1. Research Configuration"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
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
                "import pprint\n",
                "print(\"=== V0 RESEARCH CONFIGURATION ===\\n\")\n",
                "pprint.pprint(V0_CONFIG)"
            ]
        },
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "## 2. Runtime / Environment"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "import sys\n",
                "import os\n",
                "import importlib.util\n",
                "\n",
                "print(\"=== RUNTIME VERIFICATION ===\\n\")\n",
                "\n",
                "# 1. Python & OS\n",
                "print(f\"Python version: {sys.version.split()[0]}\")\n",
                "print(f\"OS: {os.name} ({sys.platform})\")\n",
                "\n",
                "assert sys.version_info.major == 3, \"Python 3 is required\"\n",
                "\n",
                "in_venv = sys.prefix != sys.base_prefix\n",
                "print(f\"Virtual environment active: {in_venv}\\n\")\n",
                "assert in_venv, \"Must run inside the project virtual environment!\"\n",
                "\n",
                "# 2. Required Packages\n",
                "required_packages = [\n",
                "    \"langchain\", \"langchain_community\", \"langgraph\", \n",
                "    \"chromadb\", \"fastembed\", \"langchain_ollama\", \"flashrank\", \"pypdf\"\n",
                "]\n",
                "missing = []\n",
                "for pkg in required_packages:\n",
                "    if importlib.util.find_spec(pkg) is None:\n",
                "        missing.append(pkg)\n",
                "        print(f\"[❌] {pkg} is MISSING\")\n",
                "    else:\n",
                "        print(f\"[✅] {pkg}\")\n",
                "assert not missing, f\"Missing required packages: {missing}\"\n",
                "\n",
                "print(\"\\n=== DEPENDENCIES PASSED ===\")"
            ]
        }
    ],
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

with open("d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb", "w") as f:
    json.dump(notebook, f, indent=4)
