# Benchmark label issue requiring review

Q16 asks: “Was a per-share dividend amount and record date declared?”

The legacy gold file marks it unanswerable because quarterly press releases do not provide the information. The confirmed 13-document corpus also includes the FY25 annual report. The saved optimized run answers using that report, reporting $0.83 per share and quarterly record dates.

This is a scope inconsistency: the question does not restrict evidence to quarterly releases, while the proposed negative label does. The label is explicitly AI-proposed and not human-verified in the legacy gold file. The current scorer and reference have been preserved for the ongoing comparison. Do not force the system to refuse valid annual-report evidence merely to satisfy this label. Independent reference review should decide whether to narrow the question or revise its answerability label, followed by rescoring every configuration with the same corrected rubric.

Saved trace: `eval_artifacts/raw/latest_optimized_retest/20261020T104405Z/Q16.json`.

## Q12: percentage direction and inconsistent reference

The new run states “a decrease of 7% (reported as (7)% year-over-year)” and cites the FY26 Q4 Windows OEM and Devices table. The unchanged legacy scorer marks this incorrect because its number extractor does not normalize either directional wording or accounting-style parenthesized percentages into a negative value.

The legacy reference is also internally inconsistent: its normalized value is 6, while its acceptable strings include both positive 6 and negative 7. This requires source review and a versioned correction applied to every configuration, not a change made only to the latest result. The current run keeps the legacy scoring result intact.

Saved trace: `eval_artifacts/raw/latest_optimized_retest/20261020T132341Z/Q12.json`.
