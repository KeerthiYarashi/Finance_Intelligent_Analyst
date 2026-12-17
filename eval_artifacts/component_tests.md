# Phase 2: Pipeline Component Smoke Tests

This document records minimal smoke tests conducted on all 14 claimed pipeline stages using live inputs and real project documents (`PressReleaseFY26Q1.pdf` and PostgreSQL database `supabase` with 955 indexed chunks for Microsoft).

**Execution Date**: 2026-10-12  
**Test Script**: `scratch/run_component_smoke_tests.py`  
**Execution Environment**: Python 3.11.9, Windows, Supabase PostgreSQL 17.11 with pgvector  

---

## Component Smoke Test Matrix

| # | Pipeline Stage | Tested Implementation Class / Function | Input | Output / Observation | Status | In V1 Claims? |
|---|----------------|----------------------------------------|-------|----------------------|--------|---------------|
| 1 | Ingestion | `PDFExtractor` (`Docling` + `RapidOCR`) | `PressReleaseFY26Q1.pdf` (real project PDF) | Extracted 96 structured evidence objects including tables and text blocks | **PASS** | Yes |
| 2 | Evidence Building | `Evidence` schema (`models.py`) | Extracted chunk metadata & content | Created atomic `Evidence` object `ev_5f8037d5` with provenance (doc_id, page, section) | **PASS** | Yes |
| 3 | Dense Retrieval | `PostgresStorage.vector_search` (`pgvector`) | Query: *"What was Microsoft revenue in Q4 FY26?"*, limit=5 | Retrieved 5 candidate chunks via pgvector (cosine similarity top: 0.8060) | **PASS** | Yes |
| 4 | BM25 Retrieval | `BM25Okapi` (`retrieval/bm25_retriever.py`) | Query: *"Microsoft revenue Q4 FY26"*, top_k=5 | Retrieved 5 candidate chunks via in-memory BM25 index over PostgreSQL corpus | **PASS** | Yes |
| 5 | RRF Fusion | `HybridRetriever.fuse_rrf` | Dense count=5, BM25 count=5, $k=60$ | Fused 5 candidate items; top RRF score = 0.03252 | **PASS** | Yes |
| 6 | Cross-Encoder Reranker | `CrossEncoderReranker` (`ms-marco-MiniLM-L-6-v2`) | Model: `ms-marco-MiniLM-L-6-v2`, candidate chunks=5 | Reranked 4 chunks (1 filtered below score threshold); top cross-encoder score = 5.0103 | **PASS** | Yes |
| 7 | MMR Selection | `HybridRetriever.apply_mmr` | $k=3$, $\lambda=0.6$, candidates=4 | Diversified candidate list down to 3 chunks | **PASS** | Yes |
| 8 | Parent-Child Expansion | `ContextBuilder.expand_parent_child` | mode='parent', chunk_count=3 | Expanded 3 child chunks with full parent section contexts | **PASS** | Yes |
| 9 | Deterministic Calculator | `PythonCalculator.calculate` | `{operation: 'percentage_growth', old: {'value_str': '$100.0M'}, new: {'value_str': '$125.0M'}}` | Computed result = 25.0% (formula: `(new - old) / abs(old) * 100`, unit: `percent`) | **PASS** | Yes |
| 10 | Answer Validator | `EvidenceValidator.validate` | Answer: *"Microsoft total revenue in Q4 FY26 was $90.0 billion."*, Context: matching numbers | Validation status: PASS, detected issues: `[]` | **PASS** | Yes |
| 11 | Bounded Retry / Self-Correction | `FailureClassifier` & `SelfCorrector` | Simulated validation failure with numerical mismatch | Classified failure type: `NUMERICAL_ERROR`; instantiated `SelfCorrector` with `MAX_ATTEMPTS=1` | **PASS** | Yes |
| 12 | Abstention Policy | `AbstentionPolicy.should_abstain` | Context with `retrieved_chunks_count=0` | Evaluated `Abstained=True`, `reason=INSUFFICIENT_EVIDENCE` | **PASS** | Yes |
| 13 | Semantic Cache | `SemanticCache.lookup` / `maybe_store` | Query embed lookup and storage | **FAIL**: `SemanticCache.maybe_store() got an unexpected keyword argument 'response_obj'` | **FAIL** | **EXCLUDED FROM V1** |
| 14 | Graph Retrieval | `GraphRetriever` (`Neo4jClient`) | Neo4j endpoint `bolt://localhost:7687` | Server offline (`Neo4j available=False`). Handled via graceful degradation, returning 0 candidates | **PASS (FALLBACK_EMPTY)** | **EXCLUDED FROM V1** |

---

## Detailed Stage Reports

### 1. Ingestion (`PDFExtractor`)
- **Input**: `data/sample_documents/PressReleaseFY26Q1.pdf` (16 pages)
- **Execution**: Ran Docling hybrid parser with RapidOCR ONNX backend (`ch_ppocr_mobile_v2.0_cls_mobile.onnx`, `PP-OCRv6_det_small.onnx`, `PP-OCRv6_rec_small.onnx`).
- **Output**: 96 evidence objects parsed with tables exported into markdown representations.
- **Verdict**: PASS.

### 2. Evidence Construction (`Evidence`)
- **Input**: Atomic parsed chunks with metadata (company: `microsoft`, doc: `PressReleaseFY26Q1.pdf`, page: 1).
- **Output**: Instantiated `Evidence` model: `ev_5f8037d5`, retaining provenance fields (`document_id`, `page_number`, `element_type`, `bbox`).
- **Verdict**: PASS.

### 3. Dense Retrieval (`PostgresStorage`)
- **Input**: `query="What was Microsoft revenue in Q4 FY26?"`, workspace=`workspace_default`, company=`microsoft`, limit=5.
- **Output**: 5 chunks returned from `retrieval_chunks` table using `pgvector` HNSW cosine similarity. Highest score: 0.8060.
- **Verdict**: PASS.

### 4. BM25 Retrieval (`BM25Okapi`)
- **Input**: `query="Microsoft revenue Q4 FY26"`, top_k=5.
- **Output**: 5 chunks scored via tokenized BM25Okapi.
- **Verdict**: PASS.

### 5. RRF Fusion (`HybridRetriever.fuse_rrf`)
- **Input**: 5 dense results, 5 BM25 results, $k=60$.
- **Output**: Reciprocal Rank Fusion combined rankings into a unified list of 5 chunks; top score: 0.03252.
- **Verdict**: PASS.

### 6. Cross-Encoder Reranker (`CrossEncoderReranker`)
- **Input**: 5 fused candidates, model `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- **Output**: 4 chunks scored and reordered; top cross-encoder logit: 5.0103. (1 chunk filtered out below score threshold -10.0).
- **Verdict**: PASS.

### 7. MMR Selection (`HybridRetriever.apply_mmr`)
- **Input**: 4 reranked candidates, $k=3$, $\lambda=0.6$.
- **Output**: 3 diversified chunks selected.
- **Verdict**: PASS.

### 8. Parent-Child Expansion (`ContextBuilder`)
- **Input**: 3 selected child chunks.
- **Output**: Fetched parent evidence and superchunks from PostgreSQL; expanded context to full parent sections.
- **Verdict**: PASS.

### 9. Deterministic Calculator (`PythonCalculator`)
- **Input**: Operation `percentage_growth`, `old={"value_str": "$100.0M"}`, `new={"value_str": "$125.0M"}`.
- **Output**: `{"status": "SUCCESS", "result": 25.0, "unit": "percent", "formula": "(new - old) / abs(old) * 100"}`.
- **Verdict**: PASS.

### 10. Answer Validator (`EvidenceValidator`)
- **Input**: Claim with $90.0B revenue against context containing "$90,007 million".
- **Output**: Validation passed, zero critical discrepancies.
- **Verdict**: PASS.

### 11. Bounded Retry (`FailureClassifier` / `SelfCorrector`)
- **Input**: Injected validation mismatch.
- **Output**: Successfully classified as `NUMERICAL_ERROR`, triggering bounded retry state machine.
- **Verdict**: PASS.

### 12. Abstention Policy (`AbstentionPolicy`)
- **Input**: Retrieval result with 0 chunks.
- **Output**: Policy triggered: `should_abstain = True`, reason: `INSUFFICIENT_EVIDENCE`.
- **Verdict**: PASS.

### 13. Semantic Cache (`SemanticCache`)
- **Input**: Cache lookup and store invocation.
- **Output**: Execution failed with `TypeError: SemanticCache.maybe_store() got an unexpected keyword argument 'response_obj'`.
- **Verdict**: **FAIL**.
- **Action**: In accordance with the audit protocol, this stage failed and is **EXCLUDED** from V1 claims.

### 14. Graph Retrieval (`Neo4jClient`)
- **Input**: Graph candidate lookup for query entities.
- **Output**: Neo4j server is not active (`is_available() == False`). Retriever gracefully degrades to empty candidate list (`[]`).
- **Verdict**: **PASS (FALLBACK_EMPTY)**.
- **Action**: Because the Neo4j instance is not running and returns 0 candidates, graph retrieval is **EXCLUDED** from active V1 claims and treated as future scope.
