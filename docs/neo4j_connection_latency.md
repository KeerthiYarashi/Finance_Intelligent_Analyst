# Neo4j connection failure latency investigation

The matched development pilot spent approximately 4.07 seconds in the V1
`knowledge_retrieve` stage per question. A separate connection-only measurement,
outside filesystem/network sandbox restrictions, returned `graph_available=false`
in 4.046 seconds. The graph was therefore unavailable during this investigation;
this is not evidence of graph retrieval effectiveness.

The original client was preserved in
`eval_artifacts/code_snapshots/neo4j_latency_before_20261019/neo4j_client.py`.

## Change

The client now supplies explicit connection and pool-acquisition timeouts of one
second, and shares successful or failed health probes for five seconds per
client. A lock prevents concurrent requests from launching redundant health
probes. Graph queries still run when healthy. Connection failures during a query
invalidate cached positive health; after the short expiry a request probes again.
Closing the client clears its health and driver. No graph nodes are changed.

These driver settings are not a strict wall-clock deadline: DNS, multiple
addresses, protocol work and OS scheduling may add overhead. A fresh live probe
after the change took 3.026 seconds and returned unavailable; an immediate cached
repeat took 0.000019 seconds. After service recovery, the negative health cache
can delay detection by up to five seconds. Constructor arguments allow timeout
and TTL adjustment for another deployment.

## Verification and interpretation

Eight dedicated tests cover timeout configuration, duplicate probes, actual query
execution, unavailable fallback, expiry/recovery, dropped connections, concurrent
requests, close and invalid configuration. The complete regression suite passed
272 tests. All 331 historical trace hashes were unchanged.

This is a reliability and latency fix, not a research novelty claim. A study
claiming graph effectiveness requires a healthy graph and recorded graph
contribution. Two Q1 lookup questions are development diagnostics and cannot
establish general accuracy or superiority over the published HiREC system.

## Matched rerun

New raw run: `eval_artifacts/raw/hirec_comparison/20261018T195809026704Z/`.
The `latency_comparison.json` checks shared question/corpus/model/settings/budget
fields against the previous paced pilot before aggregating measurements.

| Measurement | Previous V1 | Updated V1 | HiREC adaptation, new run |
| --- | ---: | ---: | ---: |
| Mean latency, two requests | 8.1721 s | 6.9977 s | 3.6778 s |
| Total model calls | 2 | 2 | 6 |
| Total input tokens | 4,124 | 4,124 | 11,251 |
| Total output tokens | 243 | 243 | 510 |
| Total list-price inference estimate | $0.0042712 | $0.0042712 | $0.0110408 |

All four new requests returned answers without reported errors or abstentions.
The V1 latency reduction was 14.37% in this development rerun. V1 still had
higher latency than the adaptation. Its inference estimate was 61.31% lower in
this sample. Runtime variation and the small sample prevent causal or general
performance claims. No independent accuracy scores were produced.

## Subsequent Docker diagnosis and recovery

After the rerun, the user clarified that Docker Desktop was running. A Docker
container inventory showed `neo4j-phase20` stopped with exit code 255. Starting
that existing container preserved its data. Once startup completed, the app's
configured credentials failed with `Neo.ClientError.Security.Unauthorized`.
The container's existing configured credentials successfully authenticated.
The application's local `.env` Neo4j user/password were synchronized with those
verified values without changing the database password. A fresh app client then
reported available and a read-only query counted **3,529 existing nodes**.

A backend process initialized before this change must restart to reload its
environment and Neo4j driver. The latency table above predates this recovery;
it must not be presented as an active-graph benchmark. A fresh end-to-end run
with graph health and contribution recorded is still required.

Read-only schema inspection found only three `FinancialFact` nodes linked to
the application's `workspace_default` / `microsoft` company, despite 2,987
evidence nodes with that scope. Their metric/period pairs were revenue/Q4 FY26,
revenue/2026 and profit/2026. No Q1 revenue fact existed in that scope, so zero
Q1 graph candidates is expected even with a working connection. Most graph
nodes are evidence, not structured financial facts.

The retriever additionally accepts equivalent quarter spellings for preserved
legacy nodes (`FY26Q4`, `Q4 FY26`, underscore forms and four-digit years).
Quarter requests are not broadened to year-only facts. This compatibility fix
does not create missing facts or prove their correctness. The focused graph,
health and experimental-graph suite passed 20 tests.
