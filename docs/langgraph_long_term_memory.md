# Built-in LangGraph long-term memory

The production orchestrator uses `langgraph.store.postgres.PostgresStore`
(`langgraph-checkpoint-postgres==3.2.0`), attached with
`StateGraph.compile(store=...)`. `FinancialLongTermStore` manages its connection
pool, initializes the native tables with `setup()`, and provides domain-specific
admission and retrieval methods.

## What is stored

- Document references: document ID, filename, source type, content hash, workspace,
  company and fiscal periods. PDF, PPTX and image references share this path.
- Admitted financial facts: metric, period, value, evidence IDs, document IDs,
  source hashes and admission receipts.

The namespace is `('finance', hex(workspace_id), hex(company_id), kind)` where kind
is `documents` or `facts`. It deliberately excludes conversation IDs so another
chat in the same authorized workspace/company can retrieve the records. Other
workspace/company namespaces stay separate.

## Execution flow

1. Completed uploads write their document reference. A scoped catalog refresh at
   lookup also registers existing documents (at most once per minute per process).
2. `knowledge_retrieve` searches stored references by named file or fiscal period,
   checks each reference against its current database document, loads that
   document's source chunks, selects up to 15 candidates (or the existing summary
   selector's bound), and merges them with hybrid/graph/fact candidates. Existing
   document-scope filters and downstream ranking/validation still apply.
3. `CompanyMemory.admit` mirrors a fact to PostgresStore only after admission
   passes. The SQL company-memory table remains available for existing graph
   integrations. Existing facts are migrated only if `check_reuse` passes.
4. `CompanyMemory.get_relevant_memory` reads both stores, then verifies current
   source hashes, evidence identity and fact support before returning a fact.

This is a persistent key/value Store integration. It uses filename/period/metric
matching; it does not create a second semantic embedding index in PostgresStore.
Original files, source evidence and vector/lexical/graph indexes retain their
existing storage and retrieval roles. Deleted or changed document references are
excluded at read time. Catalog refresh does not delete audit records.

Store failures are recorded and existing source retrieval remains available.
The workflow reports the attached Store engine and document-memory lookup
diagnostics. Existing answer-cache entries are bypassed by cache version v11.

Short-term dialogue remains separately backed by `MessagesState` and
`InMemorySaver` in RAM; this integration does not persist chat transcripts.

## Verification

`scratch/test_langgraph_long_term_memory.py` uses LangGraph's native InMemoryStore
to verify isolation, source freshness, admission, comparison coverage, and graph
integration without database or model calls.

Run `venv/Scripts/python.exe scratch/setup_langgraph_long_term_memory.py` to set up
the native PostgreSQL tables, backfill current document references, migrate only
verified facts, and verify reading them with a new connection pool. The report is
`outputs/langgraph_long_term_memory_verification.json`. The October 22, 2026 run
backfilled 14 document references and 2 admitted facts; 6 legacy facts were not
promoted. No LLM calls were made.

Official reference: https://docs.langchain.com/oss/python/langgraph/add-memory
