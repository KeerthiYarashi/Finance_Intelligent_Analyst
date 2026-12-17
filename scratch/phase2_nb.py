import json
import os

notebook_path = "d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb"

with open(notebook_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell: Corpus Discovery Markdown
nb["cells"].append({
    "cell_type": "markdown",
    "metadata": {},
    "source": [
        "## 3. Corpus Discovery\n",
        "Dynamically discover the corpus, inspect file sizes, compute SHA-256 hashes, and create a deterministic fingerprint."
    ]
})

# Cell: Corpus Discovery Code
nb["cells"].append({
    "cell_type": "code",
    "execution_count": None,
    "metadata": {},
    "outputs": [],
    "source": [
        "import os\n",
        "import hashlib\n",
        "import json\n",
        "from pathlib import Path\n",
        "\n",
        "corpus_dir = Path('../finance-rag/data')\n",
        "pdf_files = sorted(list(corpus_dir.glob('*.pdf')))\n",
        "\n",
        "corpus_manifest = []\n",
        "print(\"=== CORPUS DISCOVERY ===\\n\")\n",
        "\n",
        "for pdf_path in pdf_files:\n",
        "    size_bytes = pdf_path.stat().st_size\n",
        "    with open(pdf_path, 'rb') as f:\n",
        "        file_hash = hashlib.sha256(f.read()).hexdigest()\n",
        "    \n",
        "    manifest_entry = {\n",
        "        \"filename\": pdf_path.name,\n",
        "        \"relative_path\": str(pdf_path.relative_to(Path.cwd().parent)),\n",
        "        \"size_bytes\": size_bytes,\n",
        "        \"sha256\": file_hash\n",
        "    }\n",
        "    corpus_manifest.append(manifest_entry)\n",
        "    \n",
        "    print(f\"File: {manifest_entry['filename']}\")\n",
        "    print(f\"  Path:   {manifest_entry['relative_path']}\")\n",
        "    print(f\"  Size:   {manifest_entry['size_bytes']} bytes\")\n",
        "    print(f\"  SHA256: {manifest_entry['sha256']}\\n\")\n",
        "\n",
        "# Deterministic corpus fingerprint\n",
        "manifest_json = json.dumps(corpus_manifest, sort_keys=True)\n",
        "corpus_fingerprint = hashlib.sha256(manifest_json.encode('utf-8')).hexdigest()\n",
        "print(f\"=> CORPUS FINGERPRINT: {corpus_fingerprint}\\n\")\n"
    ]
})

# Cell: Document Loading Markdown
nb["cells"].append({
    "cell_type": "markdown",
    "metadata": {},
    "source": [
        "## 4. Document Loading & Metadata Extraction\n",
        "Load the PDFs using `PyPDFLoader` and extract `year` and `quarter` metadata using the verified regex from `ingest.py`."
    ]
})

# Cell: Document Loading Code
nb["cells"].append({
    "cell_type": "code",
    "execution_count": None,
    "metadata": {},
    "outputs": [],
    "source": [
        "import re\n",
        "from langchain_community.document_loaders import PyPDFLoader\n",
        "\n",
        "documents = []\n",
        "empty_docs = 0\n",
        "total_chars = 0\n",
        "\n",
        "for entry in corpus_manifest:\n",
        "    file_path = Path('../') / entry['relative_path']\n",
        "    loader = PyPDFLoader(str(file_path))\n",
        "    docs = loader.load()\n",
        "    \n",
        "    for doc in docs:\n",
        "        if not doc.page_content.strip():\n",
        "            empty_docs += 1\n",
        "        total_chars += len(doc.page_content)\n",
        "        \n",
        "        # Reproduce the regex extraction from ingest.py\n",
        "        filename = os.path.basename(doc.metadata.get(\"source\", \"\"))\n",
        "        match = re.search(r'FY(\\d+)(Q\\d)', filename)\n",
        "        if match:\n",
        "            doc.metadata[\"year\"] = int(\"20\" + match.group(1))\n",
        "            doc.metadata[\"quarter\"] = match.group(2)\n",
        "        else:\n",
        "            doc.metadata[\"year\"] = 2026\n",
        "            doc.metadata[\"quarter\"] = \"Q4\" # Fallback\n",
        "            \n",
        "    documents.extend(docs)\n",
        "\n",
        "print(\"=== DOCUMENT LOADING STATS ===\\n\")\n",
        "print(f\"Number of PDFs loaded: {len(corpus_manifest)}\")\n",
        "print(f\"Number of pages/documents: {len(documents)}\")\n",
        "print(f\"Total characters: {total_chars}\")\n",
        "print(f\"Empty pages: {empty_docs}\")\n",
        "\n",
        "if documents:\n",
        "    sample_meta = documents[0].metadata\n",
        "    print(f\"\\nSample metadata fields: {list(sample_meta.keys())}\")\n",
        "    print(f\"Sample metadata values: {sample_meta}\\n\")\n"
    ]
})

# Cell: Chunking Markdown
nb["cells"].append({
    "cell_type": "markdown",
    "metadata": {},
    "source": [
        "## 5. Chunking\n",
        "Split the loaded documents into chunks using `RecursiveCharacterTextSplitter`."
    ]
})

# Cell: Chunking Code
nb["cells"].append({
    "cell_type": "code",
    "execution_count": None,
    "metadata": {},
    "outputs": [],
    "source": [
        "from langchain_text_splitters import RecursiveCharacterTextSplitter\n",
        "\n",
        "text_splitter = RecursiveCharacterTextSplitter(\n",
        "    chunk_size=V0_CONFIG['chunking']['chunk_size'],\n",
        "    chunk_overlap=V0_CONFIG['chunking']['chunk_overlap'],\n",
        "    length_function=len\n",
        ")\n",
        "\n",
        "chunks = text_splitter.split_documents(documents)\n",
        "\n",
        "chunk_lengths = [len(c.page_content) for c in chunks]\n",
        "avg_length = sum(chunk_lengths) / len(chunk_lengths) if chunk_lengths else 0\n",
        "\n",
        "print(\"=== CHUNKING STATS ===\\n\")\n",
        "print(f\"Number of source documents (pages): {len(documents)}\")\n",
        "print(f\"Number of chunks generated: {len(chunks)}\")\n",
        "print(f\"Average chunk length: {avg_length:.1f} characters\")\n",
        "print(f\"Minimum chunk length: {min(chunk_lengths)} characters\")\n",
        "print(f\"Maximum chunk length: {max(chunk_lengths)} characters\\n\")\n",
        "\n",
        "print(\"=== SAMPLE CHUNKS ===\\n\")\n",
        "for i, chunk in enumerate(chunks[:2]):\n",
        "    print(f\"--- Chunk {i+1} ---\")\n",
        "    print(f\"Metadata: {chunk.metadata}\")\n",
        "    print(f\"Content snippet: {chunk.page_content[:150]}...\\n\")\n"
    ]
})

with open(notebook_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=4)
