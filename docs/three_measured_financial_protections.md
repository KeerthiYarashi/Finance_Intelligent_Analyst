# Three measured financial protections

Date: 19 October 2026 (India). These results concern production functions evaluated locally on the frozen 13-document development corpus. They are **constructed component ablations**, not generated-answer accuracy, independent human evaluation, a held-out benchmark, or comparisons with published papers.

## What was measured

We rehydrated 37 programmatically source-bound financial fact receipts from the existing corpus. Each original quote had to occur verbatim in its frozen source chunk. We constructed 69 supported answers, including equivalent million/billion conversions, and 143 corrupted answers involving fiscal period, value, currency or scale. Both production functions received the same source chunks and candidate answers. The comparison disables the relevant protective mechanism; it is not V0, HiREC or another published baseline.

| Protection | Mechanism disabled | Current mechanism | Valid answers retained |
|---|---:|---:|---:|
| Financial answer validation | 143/143 corrupted candidates accepted | 0/143 accepted | 69/69 |
| Financial memory admission | 143/143 corrupted candidates admitted | 0/143 admitted | 69/69 |
| Authoritative source refresh before admission | 74/74 obsolete-source attempts admitted | 0/74 admitted | 37/37 unchanged-source cases |

The validator and admission gate use the same constructed financial cases and share parsing utilities. These are two enforcement points, **not independent replications or two separate research novelties**. Multiple mutations share one underlying fact; the 212 financial cases must not be presented as 212 independently sampled questions.

The source-refresh audit has 111 cases: 37 unchanged sources, 37 simulated revisions that change the quoted monetary value, and 37 simulated deletions. These mutations occur in a read-only snapshot adapter. The underlying production corpus and stored memories are untouched. The no-refresh ablation still runs the production financial-admission checks, but treats the supplied old chunk as authoritative; this isolates the rehydration check.

## A fourth, exploratory retrieval check

Twelve two-quarter total-revenue questions were evaluated with production BM25 and the existing comparison supplement, each retaining at most eight complete chunks. Both specified source-receipt evidence IDs were retained in 0/12 initial selections and 9/12 supplemented selections. Mean retention of those annotated source receipts increased from 0% to 87.5%.

**This is source-receipt coverage, not exhaustive financial fact recall.** Tables or other unannotated passages may also supply correct values. The baseline is lexical BM25, not production hybrid retrieval. The final source count is matched, but source lengths and prompt-token costs can differ. Three pairs still lack both specified receipts. This check does not establish an answer-quality gain.

## Relation to cold-memory evaluation

The main 60-response comparison intentionally resets conversation history and disables company-memory and answer-cache reuse. The application does have short-term and persistent memory; that benchmark does not measure their benefit. This separate audit calls the actual memory-admission policy against current source snapshots, without writing memory or calling an LLM.

It establishes protection **at admission time**. It does not establish that previously admitted records are revalidated on every read, that document updates invalidate all dependent records, that long-term memory improves answers, or that repeated conversations are cheaper. Those require a separate warm-memory and document-update study.

## Safe wording for the presentation

> In constructed source-grounded component audits, explicit financial checks blocked 143 corrupted value, unit, currency and period candidates while retaining 69 supported candidates at both validation and memory-admission boundaries. Authoritative source refresh additionally rejected 74 obsolete-source admission attempts while retaining 37 unchanged-source cases. These results demonstrate bounded engineering protections; end-to-end accuracy, memory-reuse safety and superiority over published systems remain unestablished.

No additional pipeline feature was implemented for this result. We added a reproducible experiment and documented the behavior of existing protections. The disabled checks are mechanism ablations, not faithful literature baselines. No inference-token, API-cost or latency improvement is claimed.

## Reproduce and inspect

Run from the repository root:

```powershell
.\venv\Scripts\python.exe scratch/run_three_claim_audit.py --study eval_artifacts/research_studies/20261018T225157518299Z
```

Final audit: `eval_artifacts/raw/three_claim_audit/20261019T080514401106Z/report.json`.

The JSON contains every candidate answer, expected decision, actual decision, failure reason, source identifier, source quote, controlled revision quote, case grouping, code hashes and input hashes. Earlier exploratory runs remain preserved in the same parent directory. No raw benchmark traces were changed.
