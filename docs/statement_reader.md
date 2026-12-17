# Bounded financial statement tool

The statement reader addresses annual revenue, simple total-revenue/net-income lookups, operating margins and multi-quarter net-income comparisons without asking the language model to propose arithmetic. It reads original income-statement tables and their explicit unit captions from the same document and same or preceding page. Annual columns require an explicit twelve-month duration in a fourth-quarter filing; three-month columns remain quarterly. Six- and nine-month columns are not treated as quarters or years.

Calendar-year columns are anchored to the filing's fiscal quarter and current/prior year pair. Unsupported fiscal labels, ambiguous year headers, missing units, missing requested quarters, conflicting values and basis-specific requests fall back to the ordinary grounded pipeline. The current implementation supports dollar-denominated statements within the application's existing USD convention; it is not a general currency resolver.

Operating margins use exact source-cell operands and Decimal division, with rounding only in the displayed percentage. Receipts retain operands, periods, source hashes and the number of characters inspected by the tool. Re-verification rebuilds the result from the supplied original source chunks and checks the answer and receipt. A failed re-verification abstains rather than forwarding full tool evidence into a model prompt.

Tool evidence is separate from the LLM context budget. Up to four complete statements and their captions may exceed the generator's context limit; they are processed deterministically, never silently added to the generation prompt. Research comparisons must disclose this additional tool access. The code contains no benchmark answer values.

The answer cache uses a new policy version so older cached answers do not hide the new routing. Main benchmark results require a fresh complete run; successful development cases alone do not establish overall superiority or held-out accuracy.

Explicitly named companies are checked against name-like active company IDs before fast extraction or retrieval. Opaque IDs do not supply an invented company name. Generated-answer validation also preserves percentage direction and no longer assigns an unknown table column the filing's quarter by default. These safeguards can increase abstention on ambiguous evidence; passing the benchmark is not a reason to bypass them.
