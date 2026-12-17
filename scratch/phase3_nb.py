import json
import os

notebook_path = "d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb"

with open(notebook_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell: Embeddings Markdown
nb["cells"].append({
    "cell_type": "markdown",
    "metadata": {},
    "source": [
        "## 6. Embedding Model\n",
        "Instantiate the local embedding model: `BAAI/bge-small-en-v1.5` using `FastEmbedEmbeddings`."
    ]
})

# Cell: Embeddings Code
nb["cells"].append({
    "cell_type": "code",
    "execution_count": None,
    "metadata": {},
    "outputs": [],
    "source": [
        "from langchain_community.embeddings.fastembed import FastEmbedEmbeddings\n",
        "\n",
        "print(\"\\n=== EMBEDDING MODEL VERIFICATION ===\\n\")\n",
        "\n",
        "embedding_model = FastEmbedEmbeddings(\n",
        "    model_name=V0_CONFIG['embedding']['model']\n",
        ")\n",
        "\n",
        "# Verify embedding generation\n",
        "sample_text = \"Microsoft cloud revenue grew significantly.\"\n",
        "sample_embedding = embedding_model.embed_query(sample_text)\n",
        "\n",
        "print(f\"Model instantiated: {V0_CONFIG['embedding']['model']}\")\n",
        "print(f\"Expected dimension: {V0_CONFIG['embedding']['dimension']}\")\n",
        "print(f\"Actual dimension:   {len(sample_embedding)}\")\n",
        "\n",
        "assert len(sample_embedding) == V0_CONFIG['embedding']['dimension'], \"Embedding dimension mismatch!\"\n",
        "print(\"\\n✓ Embedding generation verified\\n\")\n"
    ]
})

# Cell: ChromaDB Markdown
nb["cells"].append({
    "cell_type": "markdown",
    "metadata": {},
    "source": [
        "## 7. ChromaDB Vector Store\n",
        "Create a clean, dedicated V0 ChromaDB index (`chroma_db_v0`) to guarantee embedding provenance."
    ]
})

# Cell: ChromaDB Code
nb["cells"].append({
    "cell_type": "code",
    "execution_count": None,
    "metadata": {},
    "outputs": [],
    "source": [
        "import os\n",
        "import shutil\n",
        "from langchain_community.vectorstores import Chroma\n",
        "\n",
        "print(\"=== CHROMADB INDEX CREATION ===\\n\")\n",
        "\n",
        "v0_persist_directory = \"../chroma_db_v0\"\n",
        "\n",
        "# We want a clean V0 index. If it exists, we clear it out to guarantee no mixing of old vectors.\n",
        "if os.path.exists(v0_persist_directory):\n",
        "    print(f\"Found existing V0 database at {v0_persist_directory}. Removing it for a clean build...\")\n",
        "    shutil.rmtree(v0_persist_directory)\n",
        "\n",
        "print(f\"Creating new V0 ChromaDB at: {v0_persist_directory} ...\")\n",
        "vector_store = Chroma.from_documents(\n",
        "    documents=chunks,\n",
        "    embedding=embedding_model,\n",
        "    persist_directory=v0_persist_directory\n",
        ")\n",
        "\n",
        "collection = vector_store._collection\n",
        "count = collection.count()\n",
        "\n",
        "print(f\"\\n✓ Successfully indexed {count} chunks into ChromaDB.\")\n",
        "assert count == len(chunks), \"Mismatch between generated chunks and indexed chunks!\"\n",
        "\n",
        "# Verify metadata of a random vector\n",
        "sample_doc = vector_store.similarity_search(\"revenue\", k=1)[0]\n",
        "print(f\"\\nSample indexed metadata: {sample_doc.metadata}\\n\")\n"
    ]
})

with open(notebook_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=4)
