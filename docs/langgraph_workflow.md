# V1 shared LangGraph workflow

The V1 `QueryOrchestrator` is a compatibility facade over the compiled
`FinanceWorkflow` in `finance-rag/orchestration/workflow.py`. Both normal chat
and SSE chat execute this same graph. Each node calls an existing domain
service; graph state carries evidence and intermediate results between nodes.

```mermaid
flowchart TD
    A[Load conversation memory] --> B[Analyze question and document scope]
    B --> C{CAG route}
    C -->|RAG or auto fallback| D{Semantic answer cache}
    C -->|CAG result| P[Persist and finish]
    D -->|Hit| P
    D -->|Miss| E[Rewrite query]
    E --> F[Hybrid retrieval]
    F --> G[Company knowledge and Neo4j retrieval]
    G --> H[Select evidence and ensure comparison coverage]
    H --> I[Expand context and align source numbering]
    I --> J[Calculate when numerical]
    J --> K[Generate answer and stream tokens]
    K --> L[Validate]
    L -->|Eligible failure, at most once| M[Self correction]
    M --> L
    L -->|Remaining eligible failure, at most once| N[Targeted answer retry]
    N --> L
    L --> O[Apply abstention policy]
    O --> P
```

Missing documents, empty evidence and temporal mismatches terminate early.
The graph permits one self-correction and one targeted answer retry, with at
most three validations. These recovery steps revise the answer using the
existing context; they do not retrieve additional missing evidence.

## Memory responsibilities

| Store | Purpose |
| --- | --- |
| Per-request LangGraph state | Query analysis, evidence, answer, validation and bounded recovery counters |
| Existing PostgreSQL conversation memory | Persistent conversation turns and follow-up resolution |
| Existing company memory | Supported financial knowledge with source evidence IDs |
| Neo4j | Relationship-based evidence lookup; IDs are rehydrated from PostgreSQL |
| Semantic answer cache | Reuse eligible answers under existing scope and freshness guards |
| Optional API CAG | Whole scoped text evidence sent to the configured API; provider prefix-cache reporting is separate |

The compiled graph is reused, but input state is fresh for every request.
This implementation does **not** add LangGraph checkpointing, crash recovery,
or resumable execution. PostgreSQL remains the durable conversation store.
Do not describe a Neo4j lookup as a full KAG implementation.

## Streaming and API contracts

`process_query()` invokes the graph and returns its final result.
`process_query_stream()` reads LangGraph custom stream events. Status,
metadata, token, done and error events retain their existing shapes.
Generation tokens are provisional until validation completes. The done
event contains the authoritative answer, which can differ after recovery
or abstention; clients must replace the provisional answer with it.

Normal chat responses and streaming done events expose `workflow` with the
engine, implementation version, unique request ID, route, executed nodes and
stage times in seconds. Repeated validation times are summed. Timings cover
completed stages before persistence, excluding persistence itself and API
serialization; they are not full request latency or Neo4j-only latency.

Streaming now includes company-memory retrieval, graph retrieval and bounded
recovery, matching normal requests. This can increase latency compared with
the earlier stream path, which skipped these components. Cross-encoder and
MMR settings retain their existing controls. The framework adds no LLM calls
by itself; eligible recovery still makes its configured model calls.

## Verification and evaluation

Run the deterministic compiled-graph regression suite from the repo root:

```powershell
.\venv\Scripts\python.exe -m unittest scratch.test_langgraph_workflow scratch.test_document_summary scratch.test_stream_events
```

Service doubles avoid private document transfers and provider quota use.
Tests cover shared execution, evidence rehydration, cache routing, scoped
summaries, bounded recovery, final answers, provider failure and fresh request
state. They do not establish a benchmark accuracy or latency improvement.
Run a new end-to-end evaluation before making those claims; preserve previous
benchmark directories. The former orchestrator source is saved under
`eval_artifacts/code_snapshots/query_orchestrator_pre_langgraph_20261016.py`.

To extend the workflow, add typed state fields and a domain node, connect its
edges, then test normal and streaming routes together. Keep provider and
storage logic in domain services rather than duplicating endpoint code.
