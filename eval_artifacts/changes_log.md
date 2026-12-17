# Changes Log: Session Modifications & Provenance

This document logs all code, configuration, and script modifications made during this audit session in compliance with Step A of the corrective audit protocol.

---

## 1. Environment Configuration (`.env`)
- **File**: `d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/.env`
- **Reason**: The existing Docker container `neo4j-phase20` was initialized with authentication credentials `neo4j/[CONTAINER_PASSWORD]`. The codebase client (`Neo4jClient`) was defaulting to password `"password"`, causing connection rejection. Added variables to align Python client with running container.
- **Diff / Content Added**:
  ```diff
  +NEO4J_URI=bolt://localhost:7687
  +NEO4J_USER=neo4j
  +NEO4J_PASSWORD=[CONFIGURED_CONTAINER_PASSWORD]
  ```
- **Security Check**: Verified that `.env` is listed on lines 2-3 of `.gitignore`. Zero plaintext credentials committed to version control or artifact logs.

---

## 2. Context Expansion Optimization (`finance-rag/orchestration/context_expansion.py`)
- **File**: `d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/finance-rag/orchestration/context_expansion.py`
- **Reason**: Diagnosed an N+1 SQL round-trip bottleneck. During parent-chunk expansion, `get_evidence()` executed sequential individual `SELECT` queries over the network to Supabase for every evidence ID, consuming ~15.9 seconds per query.
- **Diff / Modifications**:
  ```diff
  @@ -5,8 +5,13 @@
   class ContextExpander:
       def __init__(self, db: PostgresStorage):
           self.db = db
  +        self._ev_cache: Dict[str, Any] = {}
  +        self._chunk_cache: Dict[str, Any] = {}
   
       def get_evidence(self, evidence_id: str, workspace_id: str, company_id: str) -> Dict[str, Any]:
  +        cache_key = f"{workspace_id}_{company_id}_{evidence_id}"
  +        if cache_key in self._ev_cache:
  +            return self._ev_cache[cache_key]
           sql = "SELECT * FROM evidence WHERE evidence_id = %s AND workspace_id = %s AND company_id = %s;"
           with self.db.get_connection() as conn:
               with conn.cursor() as cur:
  @@ -13,6 +13,22 @@
  -                return cur.fetchone()
  +                row = cur.fetchone()
  +                self._ev_cache[cache_key] = row
  +                return row
  +
  +    def get_evidence_batch(self, evidence_ids: List[str], workspace_id: str, company_id: str) -> Dict[str, Any]:
  +        missing = [eid for eid in evidence_ids if f"{workspace_id}_{company_id}_{eid}" not in self._ev_cache]
  +        if missing:
  +            sql = "SELECT * FROM evidence WHERE evidence_id = ANY(%s) AND workspace_id = %s AND company_id = %s;"
  +            with self.db.get_connection() as conn:
  +                with conn.cursor() as cur:
  +                    cur.execute(sql, (list(set(missing)), workspace_id, company_id))
  +                    for row in cur.fetchall():
  +                        self._ev_cache[f"{workspace_id}_{company_id}_{row['evidence_id']}"] = row
  +        return {eid: self._ev_cache.get(f"{workspace_id}_{company_id}_{eid}") for eid in evidence_ids}
  ```

---

## 3. Metrics Scorer Investigation (`eval_artifacts/compute_metrics.py`)
- **File**: `d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/eval_artifacts/compute_metrics.py`
- **Reason**: Investigated why Q05 (AI business run rate: "$37 billion, up 123%") was scored Partial despite being factually accurate. Found that `len(found_kw) == len(keywords)` required all alias variations simultaneously. Tested changing to `found_kw` check.
- **Audit Action**: Per Step B of the corrective protocol, this rule is superseded by the formal per-fact rubric in `protocol_v2.md` and `compute_metrics_v2.py`.

---

## 4. Reversion to 13-Document Corpus & Full V0 Baseline Execution
- **Reason**: The user explicitly directed to discard the 4-document artificial evaluation setup and keep the original 13-document repository scope, applying the exact same 13 documents to the V0 baseline for a fair and controlled comparison.
- **Actions**:
  1. Loaded and chunked all 13 Microsoft financial filings (`data/raw/v1/microsoft/`, 350+ pages) into 1,326 chunks using `PyPDFLoader` and `RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=200)`.
  2. Built ChromaDB index `results/v0_13docs/chroma_db_13docs` using `BAAI/bge-small-en-v1.5`.
  3. Evaluated all 20 benchmark queries through V0 (k=20 retrieval, FlashRank `ms-marco-TinyBERT-L-2-v2` reranking top 4, generation via local Ollama `qwen3:8b`).
  4. Saved full raw traces to `eval_artifacts/raw/v0/` (Q01.json - Q20.json).
  5. Computed empirical V0 13-doc metrics: Recall@1: 0.0588, Recall@5: 0.6471, Recall@10: 0.8235, Recall@20: 0.9412, MRR: 0.3022.
  6. Synchronized `eval_artifacts/results.json`, `eval_artifacts/results_tables.md`, `eval_artifacts/paper_sections_v2.md`, `eval_artifacts/paper_sections.md`, and `eval_artifacts/claim_ledger_v2.csv`.

---

## 5. Scratch Scorer Update Utility (`scratch/update_scorer.py`)
- **File**: `d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/scratch/update_scorer.py`
- **Reason**: Temporary script used to perform text substitution on `compute_metrics.py`. Retained in scratch directory for audit transparency.

---

## 6. Phase 1, Phase 2, & Phase 3: Benchmark V4 Grounding & Live VLM Infrastructure
- **Date**: October 13, 2026
- **Files Modified / Created**:
  - `eval_artifacts/quarantine/`: Quarantined obsolete repeat runs (`run_2`, `run_3`) to ensure traces remain single-run self-contained.
  - `eval_artifacts/manifest_builder.py`: Automated manifest generation recording git commit (`1891c9a7`), config hash, model parameters, and 13 corpus PDF SHA-256 hashes.
  - `eval_artifacts/gold_facts.json`: Marked status as `AI-PROPOSED, NOT HUMAN-VERIFIED`. Defined normalized per-fact rubric ($37B == $37 billion == 37,000 million) and strict/relaxed evidence files and pages.
  - `eval_artifacts/compute_metrics_v3.py`: Implemented mutually exclusive category scoring (Correct, Partial, Incorrect, Correct Abstention, False Abstention), decoupled Coverage and Precision, and dual strict vs relaxed retrieval metrics.
  - `eval_artifacts/benchmark_questions_v4.json`: Reduced benchmark from 80 to 40 grounded questions (10 DEV, 30 TEST, with at least 3 per category on TEST). Every question includes exact PDF document, 1-indexed page number, and verbatim snippet or unanswerable regex search across all 13 documents. Marked `AI-PROPOSED, NOT HUMAN-VERIFIED`.
  - `eval_artifacts/benchmark_review_v4.csv`: Formatted into 5 reviewer batches of 8 questions each. All reviewer columns (`reviewer_name`, `verified_y_n`, `correction`, `reviewer_notes`) are strictly empty. TEST evaluation frozen until human verification.

---

## 7. Phase 4: DEV Tuning Results & Configuration Freeze
- **Date**: October 13, 2026
- **Script**: `scratch/run_dev_tuning.py`
- **Output Artifact**: `eval_artifacts/raw/dev_tuning/dev_tuning_summary.json`
- **Protocol Adherence**: Executed strictly across the 10 DEV benchmark questions (`DEV_01` to `DEV_10`). Zero evaluation, scoring, or leakage against the 30 TEST questions.
- **Empirical Comparison of Grids**:
  - **Grid 1 (Unweighted, Validator OFF)**: Correct: 5/10, Correct Abstention: 0/10, False Abstention: 2/10, Incorrect: 3/10. High hallucination and trap failure rate (30% incorrect) due to unguided retrieval pulling out-of-period documents and failing traps.
  - **Grid 2 (Period Boost Only = 1.25x, Validator ON)**: Correct: 1/10, Correct Abstention: 2/10, False Abstention: 6/10, Incorrect: 1/10. Traps properly handled, but slide dilution caused DEV_01 to miss primary table.
  - **Grid 3 (Standard V1: Period Boost + Source Authority, Validator ON)**: Correct: 2/10, Correct Abstention: 2/10, False Abstention: 6/10, Incorrect: 0/10 (0.0% Incorrect). Precision: 100.0%. Successfully pulled primary table for DEV_01 and completely eliminated incorrect assertions.
  - **Grid 4 (Stronger Authority, Validator ON)**: Correct: 2/10, Correct Abstention: 2/10, False Abstention: 6/10, Incorrect: 0/10. Identical answer accuracy to Grid 3 with slightly higher latency (29.44s vs 29.33s).
- **Frozen V1 Architecture Configuration**:
  - Adopted Configuration: **Grid 3 (`standard_v1`)**
  - Frozen RRF Weights:
    - `period_match`: 1.25
    - `primary_table`: 1.15
    - `press_release`: 1.10
    - `slide_summary`: 0.95
    - `conflicting_period`: 0.85
  - Frozen Architectural Flags:
    - `enable_period_boost`: true
    - `enable_source_ranking`: true
    - `enable_temporal_validator`: true
    - `enable_calculator`: true
- **Status of TEST Gate**:
  - TEST questions (`TEST_01` through `TEST_30`) remain completely frozen and un-evaluated pending human verification of batches in `eval_artifacts/benchmark_review_v4.csv`.
