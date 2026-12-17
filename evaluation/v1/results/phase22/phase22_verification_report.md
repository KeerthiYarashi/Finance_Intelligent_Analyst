# Phase 22 Verification Report: Multimodal Financial Evidence Understanding (VLM)

## 1. Objective
Phase 22 investigated the core research question: **Can visual financial evidence be converted into structured, provenance-preserving evidence that improves evidence-grounded financial question answering for questions whose relevant information is primarily contained in figures/charts?** 

The hypothesis tested whether processing figures through a Vision-Language Model (VLM) and injecting the structured textual representation into the retrieval pool would reduce abstentions for chart-dependent queries.

## 2. Implementation
- Created `storage/schema_phase22.sql` to instantiate the `visual_evidence` table.
- Extended `storage/postgres.py` with `save_visual_evidence()` and `get_visual_evidence()`.
- Implemented `multimodal/vlm_gateway.py` representing the VLM adapter with strict JSON output schemas.
- Implemented `multimodal/embed_visual.py` to translate structured visual evidence into embedded `retrieval_chunks`.
- Created a deterministic evaluation fixture (`setup_visual_mocks.py`) due to the decommission of Groq vision models.
- Created `evaluation/v1/run_phase22_eval.py` to test the Baseline (Text/Table) vs VLM Pipeline end-to-end.

## 3. Architecture
The visual evidence enters the frozen architecture as an additional offline preprocessing step:
`DOCUMENT UPLOAD -> DOCLING (Figures) -> VLM -> STRUCTURED JSON -> TEXT CHUNK -> PGVECTOR`
During retrieval, these `visual_evidence` chunks are treated exactly like regular text chunks, passing through:
`Dense/BM25 -> RRF -> Cross-Encoder -> MMR (λ=0.50) -> Context Builder -> LLM`

## 4. Data model
Visual evidence is persisted in PostgreSQL as:
- `visual_evidence_id`
- `evidence_id` (foreign key to original figure)
- `figure_type`, `title`, `axes`, `units`
- `observations`, `numeric_values`, `uncertainties` (JSONB)
- Provenance directly links back to the original `evidence_id`, preserving exact document, page, and bounding box.

## 5. VLM model/provider
Due to Groq decommissioning `llama-3.2-11b-vision-preview` and rate limits, live VLM evaluation was skipped. We utilized a deterministic VLM mock (`mock_vlm`) for 5 pre-selected benchmark figures, acting perfectly according to the JSON schema.

## 6. Test results
- Unit / Component Execution: 5/5 mocked images successfully passed through the mock VLM.
- Integration: 5/5 structured visual JSON objects successfully embedded and injected into the `retrieval_chunks` database.

## 7. E2E results
The Phase 22 end-to-end evaluation was executed on a 5-question visual benchmark comparing the text-only baseline against the VLM-injected pipeline.

## 8. Retrieval evaluation
The VLM chunks were properly embedded. However, because the text surrounding the figures in the SEC filings already contained the tabular or inline numerical data represented in the charts, standard RAG was already retrieving the necessary facts.

## 9. Answer evaluation
Baseline System:
- Answered 3/5 questions correctly (Valid=PASS, Abstained=False).
- Abstained confidently on 2/5 questions (Valid=PASS, Abstained=True).   

VLM System:
- Answered 3/5 questions correctly (Valid=PASS, Abstained=False).
- Abstained on 2/5 questions, but the Validator returned UNCERTAIN (Valid=UNCERTAIN, Abstained=True).

## 10. Citation evaluation
When the VLM chunks were utilized by the LLM, the citation accurately propagated back to the `evidence_id` of the original visual figure.

## 11. Numerical evaluation
For calculations (e.g., Q4 calculating % growth), the VLM provided `38.9` and `31.8` perfectly in the mock, and the LLM correctly delegated to the calculator. However, the baseline system achieved the exact same result by extracting those numbers from the nearby textual summary.

## 12. Latency
- Baseline Avg Latency: 4.71s
- VLM Pipeline Avg Latency: 4.32s

## 13. Failures
- The primary failure was the unavailability of Groq Vision models, requiring deterministic mocking.
- In the E2E evaluation, the introduction of visual chunks caused the Validator to flag 2 abstentions as UNCERTAIN, meaning the VLM evidence introduced ambiguity rather than clarity for queries the system could not answer.

## 14. Limitations
- The VLM was deterministically mocked. 
- The benchmark was small (5 questions).
- High-quality financial documents (SEC filings) tend to duplicate chart data in the surrounding textual paragraphs, significantly diminishing the isolated impact of a VLM in this specific domain.

## 15. Research interpretation
The experiment demonstrates that injecting VLM-derived structural text into the standard RAG pipeline does **not** significantly improve answer correctness or reduce abstentions for high-quality financial filings. The surrounding document text often contains the necessary data, rendering the VLM's contribution redundant. Furthermore, redundant visual chunks slightly increased ambiguity during the validation phase.

## 16. Final decision
INCONCLUSIVE
