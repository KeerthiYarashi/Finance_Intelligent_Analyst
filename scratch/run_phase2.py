import os
import hashlib
import json
import re
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

V0_CONFIG = {
    "chunking": {
        "chunk_size": 1200,
        "chunk_overlap": 200,
    }
}

corpus_dir = Path('finance-rag/data')
pdf_files = sorted(list(corpus_dir.glob('*.pdf')))

corpus_manifest = []
print("=== CORPUS DISCOVERY ===\n")

for pdf_path in pdf_files:
    size_bytes = pdf_path.stat().st_size
    with open(pdf_path, 'rb') as f:
        file_hash = hashlib.sha256(f.read()).hexdigest()
    
    manifest_entry = {
        "filename": pdf_path.name,
        "relative_path": str(pdf_path),
        "size_bytes": size_bytes,
        "sha256": file_hash
    }
    corpus_manifest.append(manifest_entry)
    
    print(f"File: {manifest_entry['filename']}")
    print(f"  Path:   {manifest_entry['relative_path']}")
    print(f"  Size:   {manifest_entry['size_bytes']} bytes")
    print(f"  SHA256: {manifest_entry['sha256']}\n")

# Deterministic corpus fingerprint
manifest_json = json.dumps(corpus_manifest, sort_keys=True)
corpus_fingerprint = hashlib.sha256(manifest_json.encode('utf-8')).hexdigest()
print(f"=> CORPUS FINGERPRINT: {corpus_fingerprint}\n")

documents = []
empty_docs = 0
total_chars = 0

for entry in corpus_manifest:
    file_path = Path(entry['relative_path'])
    loader = PyPDFLoader(str(file_path))
    docs = loader.load()
    
    for doc in docs:
        if not doc.page_content.strip():
            empty_docs += 1
        total_chars += len(doc.page_content)
        
        # Reproduce the regex extraction from ingest.py
        filename = os.path.basename(doc.metadata.get("source", ""))
        match = re.search(r'FY(\d+)(Q\d)', filename)
        if match:
            doc.metadata["year"] = int("20" + match.group(1))
            doc.metadata["quarter"] = match.group(2)
        else:
            doc.metadata["year"] = 2026
            doc.metadata["quarter"] = "Q4" # Fallback
            
    documents.extend(docs)

print("=== DOCUMENT LOADING STATS ===\n")
print(f"Number of PDFs loaded: {len(corpus_manifest)}")
print(f"Number of pages/documents: {len(documents)}")
print(f"Total characters: {total_chars}")
print(f"Empty pages: {empty_docs}")

if documents:
    sample_meta = documents[0].metadata
    print(f"\nSample metadata fields: {list(sample_meta.keys())}")
    print(f"Sample metadata values: {sample_meta}\n")

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=V0_CONFIG['chunking']['chunk_size'],
    chunk_overlap=V0_CONFIG['chunking']['chunk_overlap'],
    length_function=len
)

chunks = text_splitter.split_documents(documents)

chunk_lengths = [len(c.page_content) for c in chunks]
avg_length = sum(chunk_lengths) / len(chunk_lengths) if chunk_lengths else 0

print("=== CHUNKING STATS ===\n")
print(f"Number of source documents (pages): {len(documents)}")
print(f"Number of chunks generated: {len(chunks)}")
print(f"Average chunk length: {avg_length:.1f} characters")
print(f"Minimum chunk length: {min(chunk_lengths)} characters")
print(f"Maximum chunk length: {max(chunk_lengths)} characters\n")

print("=== SAMPLE CHUNKS ===\n")
for i, chunk in enumerate(chunks[:2]):
    print(f"--- Chunk {i+1} ---")
    print(f"Metadata: {chunk.metadata}")
    print(f"Content snippet: {chunk.page_content[:150]}...\n")
