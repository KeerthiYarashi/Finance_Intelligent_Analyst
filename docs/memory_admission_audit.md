# Financial memory admission audit — 17 October 2026

This change completes the first research-development step: audit and strengthen
company-memory admission and direct financial claim validation. It does not
implement the complete proposed research method or establish paper superiority.

## Findings

The former `CompanyMemory.admit` function did not inspect validation status or
the structured abstention flags. The workflow checked those before calling it,
but direct callers could bypass that boundary. More materially, admission used
metric and period words from the query and stored up to 255 characters of the
answer as a value, without independently binding the claimed value to evidence.
Source evidence IDs alone were sufficient; their current content and scope were
not checked by admission. Quarterly queries could be reduced to an annual label.
JSON-encoded source ID arrays could also propagate as strings to later lookup.

The direct numerical validator checked only an initial amount/percentage, used
substring matching, and could accept a number appearing under another metric.
Its older dollar grounding included a factor-of-1000 fallback without requiring
explicit unit compatibility. SOURCE-number citations were not range-checked.

## Changes

`orchestration/financial_facts.py` contains a conservative shared prose parser.
It identifies selected financial metrics, explicit scaled amounts, supported
currencies, percentages, percentage points, basis points, and per-share amounts.
Decimal normalization distinguishes scales and signs, including parentheses.
Equivalent explicitly stated scales can match without guessing a conversion.

Memory admission requires PASS, no error/abstention/refusal, one explicit metric
and fiscal period, and one supported prose fact. It rejects derived calculation
results and growth/change/forecast questions rather than storing them as reported
levels. It rehydrates source chunks from scoped storage, checks scope, chunk and
document identity, evidence IDs, exact content and the fact association. Only
supporting chunks enter the receipt. It stores the normalized value, unit,
currency, source hashes and policy metadata using existing schema columns.
Conflicting records remain untouched through `ON CONFLICT DO NOTHING`.

The validator checks all recognized explicit quantities in direct answers,
checks metric/period binding where unambiguous prose is available, and rejects
SOURCE references outside the supplied list. Calculation-result verification
retains its existing path. Cache version `v6_verified_financial_claims` prevents
reuse of prior-version answers without recomputation; old records are preserved.

## Preserved baseline and checks

`eval_artifacts/code_snapshots/memory_admission_baseline_20261017T041951Z/`
contains pre-change source, requirements, schema, benchmark questions/scorer and
the historical manifest. Its manifest hashes 331 existing raw JSON artifacts;
their contents were not rewritten. The historical manifest records a previous
run's configuration, not a claim about today's active runtime. No credentials,
private environment values, database contents or Neo4j nodes were copied or
changed by this audit.

The twelve-case **synthetic admission-function audit** accepted two valid cases
and rejected ten invalid cases after the change. The old function accepted all
twelve. This comparison calls the function directly; the old workflow already
prevented some flag-related cases before calling admission. These numbers are
not deployed-pipeline incident counts, generalization estimates, or RAG scores.

Reproduce the audit from the repository root:

```powershell
.\venv\Scripts\python.exe scratch\run_memory_admission_audit.py --baseline eval_artifacts\code_snapshots\memory_admission_baseline_20261017T041951Z
.\venv\Scripts\python.exe -m unittest scratch.test_financial_memory_admission scratch.test_company_memory scratch.test_validator scratch.test_langgraph_workflow
```

## Limits and next work

- The parser verifies a bounded set of explicit prose facts. It does not infer
  arbitrary table columns, implicit units, calendar-period semantics, segment
  identity, GAAP/non-GAAP basis, or restatements. Ambiguous facts are not admitted.
- General validation remains partial: unparsed fact bindings are not proof of
  correctness. Explicit-quantity checks can increase false abstentions when
  evidence uses implicit table units; that tradeoff needs end-to-end evaluation.
- Admission hashes are receipts. Reuse-time hash verification, invalidation
  propagation and an audit/migration of legacy memory records remain future work.
- Retrieval now recognizes canonical quarterly periods and specific metric names
  alongside legacy generic metric names. Existing graph nodes remain unchanged;
  this does not synchronize new memory admissions into Neo4j automatically.
- Structured stored values use the existing DOUBLE PRECISION column; exact
  decimal strings remain in the receipt. Financial calculation accuracy is not
  established merely by storing this floating-point projection.
- Run a fresh held-out RAG benchmark before making accuracy, cost or literature
  comparison claims. Coverage-guided retrieval recovery is a separate next step.
