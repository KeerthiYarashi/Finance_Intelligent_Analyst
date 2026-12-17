import os, sys, time, json
import dotenv
dotenv.load_dotenv()
sys.path.insert(0, "finance-rag")

from storage.postgres import PostgresStorage
from orchestration.context_expansion import ContextExpander

db = PostgresStorage()

# Fetch candidate chunks from a real query trace
with open("eval_artifacts/raw/v1/run_1/Q01.json", "r", encoding="utf-8") as f:
    trace = json.load(f)

# Reconstruct chunk candidates
candidate_chunks = []
with db.get_connection() as conn:
    with conn.cursor() as cur:
        cids = [c["chunk_id"] for c in trace.get("reranked_chunks", [])[:4]]
        cur.execute("SELECT * FROM retrieval_chunks WHERE chunk_id = ANY(%s)", (cids,))
        candidate_chunks = cur.fetchall()

print(f"Loaded {len(candidate_chunks)} candidate chunks for profiling.")

# Test ContextExpander with the new batch/caching optimization
expander = ContextExpander(db)

# 1. First expansion run (measures cached/batched latency)
t0 = time.time()
expanded_chunks = expander.expand(candidate_chunks, mode="parent", superchunk_window=1)
t_elapsed_run1 = time.time() - t0

# 2. Second expansion run (fully cached)
t1 = time.time()
expanded_chunks_2 = expander.expand(candidate_chunks, mode="parent", superchunk_window=1)
t_elapsed_run2 = time.time() - t1

print("--- PROFILING RESULTS ---")
print(f"Candidate chunks: {len(candidate_chunks)}")
print(f"Expanded chunks:  {len(expanded_chunks)}")
print(f"Run 1 Latency (with batch fetch): {t_elapsed_run1:.4f}s")
print(f"Run 2 Latency (with warm cache):  {t_elapsed_run2:.4f}s")
print(f"Cached evidence items in memory:  {len(expander._ev_cache)}")
print(f"Cached chunk items in memory:     {len(expander._chunk_cache)}")
