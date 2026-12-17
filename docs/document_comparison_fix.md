# Stored-quarter comparisons and complete summaries

An explicit filename previously restricted all evidence to that file, even when
the question requested a comparison with another stored fiscal quarter. Bare
quarter wording such as `25 q4` was also not recognized as FY25 Q4.

The shared period extractor now recognizes that wording. For an explicit
comparison anchored to a named document, document scope includes stored filings
for the additional requested periods within the same workspace and company.
Ordinary single-document requests remain restricted to that document.

Summary selection reserves source diversity across documents before adding more
passages from the same document. Follow-up comparison resolution retains the
previous fiscal quarter, including quarters encoded in filenames. The answer
cache version changes to prevent reuse of responses from the previous scope policy.

The old 400-token answer cap could cut off detailed summaries. Summary responses
now default to 1600 output tokens (`LLM_SUMMARY_MAX_TOKENS`), and comparisons to
1200 (`LLM_COMPARISON_MAX_TOKENS`), with the ordinary configured answer limit as
a minimum. Both streaming and non-streaming generation apply these budgets.
These limits still bound output length; this is not an unlimited continuation mechanism.

Read-only verification against the configured database confirmed that the
reported FY26 Q4 vs `25 q4` question selects evidence from both
`msft_fy26_q4_earnings` and `msft_fy25_q4_earnings`. No external model call was
made for this verification. Compiled-workflow regression tests exercise both
response modes with deterministic generation doubles.

## Website MMR and statement captions

The website enables MMR with final_top_k=4 and lambda=0.6. This can discard an
absolute-value statement while retaining a percentage-only table. Statement
coverage now runs after diversification and summary selection. Generic quarter
comparisons use the source-bound statement reader for revenue, operating income,
and GAAP net income when complete supported cells and captions are available.

The reader handles explicit mixed date headers such as `2025` beside
`June 30, 2024`, distinguishes three-month from twelve-month columns, and prefers
each requested quarter's own filing for citations. Source hashes and the exact
answer are re-verified before return. Comparison refusals are flagged as
abstentions even when an inspection validator accepts abstention text.

The running local `/api/v1/chat/stream` endpoint was verified with the reported
`comapre` question and website settings. It returned FY25Q4 and FY26Q4 only,
citations from both PDFs, PASS statement verification, and zero generation calls.
Result: `outputs/live_q4_comparison/api_stream_verification.json`.

## Revenue growth draft replaced by numerical abstention

The reported draft-to-abstention message is emitted by the numerical-input
validation policy, rather than an output-token limit. Growth requests previously
used an LLM-extracted calculation plan and skipped the deterministic statement
reader. A fluent draft could therefore be replaced when operands did not pass
source binding.

Quarterly total-revenue growth between two explicit periods now uses the statement
reader when complete supported cells and unit captions exist. It preserves an
explicit `from A to B` direction, uses Decimal arithmetic, displays both operands
and the formula, and re-verifies the answer and source hashes. Missing units,
zero denominators, conflicting values and specialized financial bases still
fall back to the existing grounded path. Multi-metric questions are not silently
answered as revenue-only requests. Cache version v12 bypasses older results.

The exact reported question was verified against stored PDFs through workflow
calculate, generate, validate and finalize stages with model calls disabled:
`(90007 - 76441) / 76441 × 100 = 17.75%`. Both native quarter PDFs are cited,
validation passes and abstained is false. The receipt is stored in
`outputs/revenue_growth_statement_verification.json`. This check is not a browser
or full HTTP-stream test.
