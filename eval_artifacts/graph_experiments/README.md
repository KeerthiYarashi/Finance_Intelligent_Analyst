# Isolated LLM graph experiment

The production graph and historical evaluation traces are not overwritten.
Experimental nodes use **LLMCompany, LLMFinancialFact, LLMEvidence, LLMDocument**
and a required `graph_namespace`. The live app continues to query the original labels.

`scratch/run_llm_graph_experiment.py` exports the production nodes, properties,
and relationships before any graph writes, and verifies their fingerprint afterward.
This JSON is a logical snapshot, not a Neo4j native database dump.

The extractor uses the existing configured LLM gateway to generate schema-constrained
JSON facts from original document chunks. It is a custom LLM graph generator;
it does not install or use LangChain's LLMGraphTransformer. It never executes
LLM-generated Cypher. Quote, value and provenance guards do not establish semantic
correctness: period/metric associations still require evaluation and auditing.

The frozen 13-PDF SHA-256 manifest and all source chunks are fingerprinted. All
782 current chunks are scheduled in 52 deterministic batches of at most roughly
16,000 characters (an individual oversized chunk is retained). Extraction requests
at most 4 facts per batch, with a 900-token output limit and 60 seconds between
request starts, to respect the observed 1,000-output-tokens-per-minute quota. These limits are part
of the method and can reduce graph coverage. Each successful batch records raw
model output, accepted/rejected facts and reported token usage. Model errors stop
the build promptly; rerunning resumes checkpoints without repeating successful calls.

Run from the repository root in PowerShell:

```powershell
.\venv\Scripts\python.exe scratch/run_llm_graph_experiment.py --namespace llm_graph_compact_v1 --evaluate
```

Full evaluation is refused while extraction is incomplete. When complete, the real
20-question runner uses the experimental graph with CE disabled, the current shared
selector/validator and a separate `eval_artifacts/raw/v1_llm_graph_compact_v1/run_1` directory.
All original source chunks still come from PostgreSQL, including hybrid retrieval;
only graph construction differs. Metrics are stored beside the build checkpoints.

Do not compare pilot/subset builds as full-corpus experiments. Do not compare
construction methods as a controlled result unless model settings, database corpus,
question set, selector, and validator also match. Current gold/scorer limitations
remain applicable. The existing graph's facts originate in accumulated company
memory; that graph is not necessarily complete or independent of earlier queries.
This is a comparison of construction methods, not a guarantee that the LLM graph wins.

Checkpoints must be resumed with unchanged inputs, prompts and model settings.
Use a new namespace and output folder when changing the extraction method.

The earlier `llm_graph_v1` pilot used a 14-fact / 2,200-token request budget. It
stopped after two batches on the provider's output-per-minute limit. It is kept
separate and must not be combined with the compact experiment.
