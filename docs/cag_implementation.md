# API-only Cache-Augmented Generation

References:
- CAG paper: https://arxiv.org/abs/2412.15605v2
- Provider caching: https://console.groq.com/docs/prompt-caching
- Model: https://console.groq.com/docs/model/openai/gpt-oss-20b

## Current implementation

The application uses **Groq API only** for CAG, reusing the existing `GROQ_API_KEY`. No local LLM is loaded by the API CAG path. The previous native KV prototype remains in `orchestration/cag.py` for historical comparison, but application construction and the evaluation CLI now select `GroqCAGEngine` from `orchestration/cag_api.py`.

This is an **API adaptation of CAG**, not an exact reproduction of the paper's offline KV save/load lifecycle. Groq automatically manages reusable prompt computation. We cannot explicitly save, restore, clear, or guarantee retention of the provider's KV state. A stable knowledge prefix alone does not prove a cache hit.

The CAG model defaults to `openai/gpt-oss-20b`: Groq documents prompt caching for GPT-OSS models, but not for the existing Qwen API model. The original RAG model remains separately configured; do not attribute CAG measurements to Qwen or local Ollama.

## Execution

1. Resolve explicitly named documents within the current workspace and company. Without a filename, the entire company/workspace text corpus is the scope.
2. Read every nonempty text, heading and table evidence record in that scope. No dense/BM25/graph ranking, top-K selection, table clipping or context compression is performed.
3. Construct a deterministic system-message prefix containing instructions, scope/source fingerprints and full evidence with filenames, pages and evidence IDs.
4. Place the current question and conversation context in a separate final user message. Never include a previous assistant answer as the response to a new question.
5. Check the complete context against capacity. Reject oversized scopes rather than silently truncating documents.
6. Send the request through the configured Groq key. The provider may reuse computation for matching prefix tokens.
7. Apply the existing rule-based validator and abstention policy. The shared CAG handler runs for both chat endpoints.

The existing semantic **answer** cache is bypassed in CAG mode. Every question calls the model again. Provider cache use is a different mechanism.

Full source text is sent to the API in CAG mode; this can involve more evidence than the normal RAG path. Scope and payload size should be considered when evaluating latency and token costs.

## Configuration

```powershell
.\venv\Scripts\python.exe -m pip install -r finance-rag/requirements-cag.txt
```

Supported settings:

| Setting | Default |
| --- | --- |
| `CAG_MODE` | `rag` |
| `CAG_API_MODEL` | `openai/gpt-oss-20b` |
| `CAG_API_CONTEXT_TOKENS` | `131072` |
| `CAG_API_MAX_OUTPUT_TOKENS` | `1000` |

The configured API model must support prompt caching. Model context capacity is separate from account token-per-minute quotas. API errors/quotas produce an availability failure, not a fabricated answer.

If cached `o200k_base` tokenizer assets are present, the local tokenizer counts ordinary GPT-OSS text with extra allowance for chat framing. No local inference is involved. If assets are missing, the check uses a conservative UTF-8-byte upper bound and reports that method; it never initiates an unbounded tokenizer download while serving a chat.

## Run the UI backend

Stop the existing backend and run:

```powershell
.\run_backend_cag.bat
```

This enables `CAG_MODE=auto` and the existing API RAG fallback only in that terminal. It does not edit private `.env` files, change historical RAG evaluations, or mutate Neo4j.

The normal backend launcher preserves baseline behavior.

Both `/api/v1/chat` and `/api/v1/chat/stream` accept optional `generation_mode`:

| Mode | Behavior |
| --- | --- |
| `rag` | Existing retrieval pipeline and semantic answer cache. |
| `cag` | Strict API CAG; availability/context failure returns `CAG_UNAVAILABLE`, without silently switching pipelines. |
| `auto` | Try API CAG; on availability/context failure, run existing RAG and report the fallback. |

Example:

```json
{
  "workspace_id": "workspace_default",
  "company_id": "microsoft",
  "message": "Summarize the key metrics in FY26_Q1_Slides.pdf",
  "generation_mode": "cag"
}
```

CAG currently emits progress/status events and then the complete validated answer through the streaming endpoint. Token-by-token CAG generation is not implemented. Normal RAG token streaming is unchanged. There is no new UI mode selector; the launcher/environment selects the default.

## Cache verification and freshness

The `cag` metadata reports:

- Provider, model, backend and prompt-template version.
- `cached_tokens` and `kv_cache_hit`, based **only** on provider usage.
- `kv_cache_hit=null` and `cache_verification=unreported` when usage is absent. A repeated prefix does not turn this into a verified hit.
- Context scope, source fingerprint, evidence count and token-count method.
- Token usage, finish reason, provider prompt/completion times and observed wall time.
- `retrieval_used=false`, `answer_cache_used=false`, `local_llm_used=false` and `corpus_truncated=false`.

Evidence is read fresh on every question; content, source hashes, scope or source metadata changes alter the prefix fingerprint. Provider-side cache expiry and eviction remain outside application control. Do not infer a speedup from one request, or claim all document tokens were cached when usage only reports partial reuse.

## Verification

```powershell
.\venv\Scripts\python.exe -m unittest scratch.test_cag_api scratch.test_document_summary scratch.test_stream_events

# Real API calls on explicitly synthetic evidence; not a financial benchmark.
.\venv\Scripts\python.exe scratch/run_cag_eval.py --smoke

# Require actual provider cache usage for a research cache-verification run.
.\venv\Scripts\python.exe scratch/run_cag_eval.py --smoke --require-cache-hit

# Complete indexed document; runs must be authorized for the API data scope.
.\venv\Scripts\python.exe scratch/run_cag_eval.py --document FY26_Q1_PressRelease.pdf --question "What was Microsoft revenue in FY26 Q1?" --repeat 2

# Strict whole-corpus check: no retrieval/truncation fallback.
.\venv\Scripts\python.exe scratch/run_cag_eval.py --all-documents --question "What was Microsoft revenue in FY26 Q1?" --repeat 2
```

The API CLI writes unique JSON files under `eval_artifacts/raw/cag_api/`, preserving historical results. Earlier native traces remain under `eval_artifacts/raw/cag/` and must not be presented as API results.

The real API smoke test returned the correct values for two different synthetic questions. At that verification, the provider did **not** report cached-token usage, so provider KV reuse was **not verified**. Correct answers establish working API generation, not proof of CAG cache effectiveness.

After explicit user approval, the complete indexed `FY26_Q1_PressRelease.pdf` was sent for a real-document test. Groq rejected the request with HTTP 413: the account TPM limit was **8,000**, while the complete request required **10,868** tokens under the tested settings. This was an API account quota rejection, not model context overflow or a validation failure. No answer or cache-reuse score was produced. The diagnostic trace is `eval_artifacts/raw/cag_api/scoped_eval_20261015T201041227233Z.json`; prior failure attempts are preserved separately. The document was not truncated to make the test pass.

## Research limitations

- Full 13-document CAG is only valid if all scoped text/table evidence fits the API context and quota. A named-document test is a scoped experiment, not a fair replacement for the 13-document benchmark.
- CAG has no ranked retrieved list; retrieval MRR/Recall@K are not applicable.
- This initial path validates generated figures but does not run the RAG calculator planner or correction/retry stages. Report this difference in comparisons.
- Images/figures are not interpreted by this text-based CAG path.
- Default RAG uses a different model unless configured otherwise. Use the same model, corpus, generation settings and validation policy for controlled CAG-versus-RAG claims.
- Improvements in answer quality or latency remain unproven until controlled evaluation and provider cache usage are verified.
