import sys, json, statistics
sys.path.append('finance-rag')
from storage.postgres import PostgresStorage

s = PostgresStorage()
with s.get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT length(content) as l, chunk_type, document_id FROM retrieval_chunks WHERE workspace_id = 'workspace_default';")
        v1_rows = cur.fetchall()

v1_lens = [r['l'] for r in v1_rows]
v1_doc_counts = {}
for r in v1_rows:
    doc = r['document_id']
    v1_doc_counts[doc] = v1_doc_counts.get(doc, 0) + 1

# V0 chunks
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

v0_chroma = Chroma(persist_directory="results/v0_13docs/chroma_db_13docs", embedding_function=FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5"))
v0_chunks = v0_chroma.get()
v0_lens = [len(doc) for doc in v0_chunks['documents']]
v0_doc_counts = {}
for meta in v0_chunks['metadatas']:
    fn = meta.get('filename')
    v0_doc_counts[fn] = v0_doc_counts.get(fn, 0) + 1

print("=" * 80)
print("AUDIT ITEM 4: CHUNK AND DENSE RETRIEVAL COMPARISON")
print("=" * 80)
print(f"V0 Chunk Count: {len(v0_lens)}")
print(f"  Mean Length   : {statistics.mean(v0_lens):.1f} chars")
print(f"  Median Length : {statistics.median(v0_lens):.1f} chars")
print(f"  Min / Max     : {min(v0_lens)} / {max(v0_lens)} chars")

print(f"\nV1 Chunk Count: {len(v1_lens)}")
print(f"  Mean Length   : {statistics.mean(v1_lens):.1f} chars")
print(f"  Median Length : {statistics.median(v1_lens):.1f} chars")
print(f"  Min / Max     : {min(v1_lens)} / {max(v1_lens)} chars")

print("\n--- Document Chunk Distribution ---")
print(f"{'Document / Filename':35s} | {'V0 Chunks':10s} | {'V1 Chunks':10s}")
print("-" * 65)
all_keys = sorted(list(set(list(v0_doc_counts.keys()) + list(v1_doc_counts.keys()))))
for k in all_keys:
    print(f"{k:35s} | {str(v0_doc_counts.get(k, 0)):10s} | {str(v1_doc_counts.get(k, 0)):10s}")
