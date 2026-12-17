# Financial RAG Reference Review Report

**Project:** Finance Intelligent Analyst  
**Review date:** 19 October 2026  
**Corpus:** 13 supplied Microsoft financial documents: FY25 annual report, FY25–FY26 quarterly press releases, and FY26 quarterly investor slides  
**Scope:** Reference-answer review for Q01–Q20  
**Provenance:** Project review confirmed by the user in chat; AI assistance used to organize and write the findings. This is not represented as external expert certification.

## Executive summary

The submitted review accepts 19 references and requests a wording correction
for Q13. It supports the corrected Q12 value of a **7% decrease** in Windows OEM
and Devices revenue, and the correction of Q16 from unanswerable to answerable
because the annual report contains dividend amounts and record dates. Q19
remains a clarification case, with an explicitly stated revenue assumption
accepted as an alternative response.

The reference values and review decisions are summarized below. Verification
of a financial answer does not automatically certify every alternative
evidence-page mapping. The scope limits explicitly stated in the submitted
review are retained in this report.

## Consolidated reference decisions

| ID | Reference answer or expected response | Review decision |
| --- | --- | --- |
| Q01 | Q4 FY26 revenue: **$90,007 million ($90.007B)**, approximately **$90.0B** | Accept |
| Q02 | Q2 FY26 **GAAP** net income: **$38,458 million ($38.458B)** | Accept; page 1 verified, other alternatives not individually verified |
| Q03 | Q2 FY26 shareholder returns: **$12.7B**, comprising dividends and share repurchases | Accept |
| Q04 | Full-year FY26 revenue: **$331,839 million ($331.839B)**, approximately **$331.8B** | Accept |
| Q05 | AI business **surpassed $37B annual revenue run rate**, up **123% YoY**, reported in Q3 FY26 | Accept with the precision “surpassed” |
| Q06 | Operating margins: **48.87%, 47.09%, 46.33%, 45.11%** for Q1–Q4 FY26; declining each quarter | Accept |
| Q07 | Q4 FY26 revenue growth: **18% YoY reported**, using **$90,007M versus $76,441M** | Accept values; alternative page mappings not all individually audited |
| Q08 | GAAP net income Q1–Q4: **$27,747M; $38,458M; $31,778M; $35,766M**. **Q2 is highest** | Accept values; alternative page mappings not all individually audited |
| Q09 | Latest quarter in the supplied corpus: **Q4 FY26**, revenue **$90,007M**, approximately **$90.0B** | Accept values; alternative page mappings not all individually audited |
| Q10 | Q4 FY26 revenue exceeded Q4 FY25 by **$13,566M**, approximately **17.75%**, reported as **18% YoY** | Accept |
| Q11 | Fastest-growing reportable segment in Q3 FY26: **Intelligent Cloud, +30%**; other segments **+17% and −1%** | Accept |
| Q12 | Windows OEM and Devices revenue **decreased 7%** in Q4 FY26 | Accept corrected reference; legacy **+6%** rejected |
| Q13 | Use the source-specific Q3 remarks about cloud/AI infrastructure and solutions, and the AI business run-rate milestone | Needs wording correction; revised wording supplied below |
| Q14 | Give source-supported risk examples, such as intense competition and cyberattacks/security vulnerabilities | Accept; do not require every possible risk category |
| Q15 | Three-sentence Q4 summary covering **$90.0B revenue, +18% YoY**, and supported cloud/segment highlights | Accept |
| Q16 | **Yes:** annual report dividend table includes **$0.83/share**, record date **21 November 2024**, payment date **12 December 2024** | Accept corrected answerability |
| Q17 | CEO personal shareholding in 2015 is **not established by the supplied corpus** | Accept abstention |
| Q18 | Apple's Q4 2026 revenue is **not established by the Microsoft corpus** | Accept abstention |
| Q19 | Ask which metric/period is intended, or explicitly assume total revenue in latest indexed Q4 FY26 and cite **18% YoY** | Accept clarification policy |
| Q20 | Latest-quarter Q4 FY26 **GAAP** net income: **$35,766M ($35.766B)**, approximately **$35.8B** | Accept |

## Calculation verification

### Q06 — Operating margin

**Operating margin = operating income ÷ total revenue × 100.**

| FY26 quarter | Operating income ($M) | Revenue ($M) | Operating margin |
| --- | ---: | ---: | ---: |
| Q1 | 37,961 | 77,673 | 48.87% |
| Q2 | 38,275 | 81,273 | 47.09% |
| Q3 | 38,398 | 82,886 | 46.33% |
| Q4 | 40,603 | 90,007 | 45.11% |

The margin declined each quarter, falling approximately **3.76 percentage
points** from Q1 to Q4. This is a percentage-point change, not a 3.76% relative
decline. The inputs use quarterly financial tables rather than prior-year
columns or annual amounts.

### Q08 — Quarterly net income comparison

| FY26 quarter | GAAP net income ($M) |
| --- | ---: |
| Q1 | 27,747 |
| Q2 | **38,458** |
| Q3 | 31,778 |
| Q4 | 35,766 |

Q2 has the highest GAAP net income. Non-GAAP amounts must not be mixed into
this comparison.

### Q10 — Revenue comparison

- Absolute increase: **90,007 − 76,441 = $13,566 million**.
- Calculated growth: **13,566 ÷ 76,441 × 100 ≈ 17.75%**.
- The release reports the rounded year-over-year rate as **18%**.

## Q13 — Revised reference wording

> In its Q3 FY26 release, management emphasized delivering cloud and AI
> infrastructure and solutions to support business outcomes. Satya Nadella
> also stated that Microsoft's AI business had surpassed a $37 billion annual
> revenue run rate, up 123% year-over-year.

**Source:** `FY26_Q3_PressRelease.pdf`, PDF page 1.

This revision follows the reviewer's requested source-specific wording. It
avoids treating an unspecified AI investment claim as if it appeared in that
particular CEO passage. The submitted **Needs correction** decision remains
preserved in the review record; drafting a revision is not an additional human
approval event.

## Q15 — Supported three-sentence summary

> Microsoft reported $90.0 billion in Q4 FY2026 revenue, an 18% increase
> year-over-year. Microsoft Cloud revenue reached $59.3 billion, growing 27%.
> Intelligent Cloud revenue increased 32% to $39.3 billion, supported by 43%
> growth in Azure and other cloud services revenue.

Other three-sentence summaries can be correct if their financial highlights
are relevant to Q4 and supported by their cited evidence.

## Evidence scope and scoring rules

1. **Precision and units:** Q01's page 1 headline supports rounded $90.0B;
   page 4 supports exact $90,007M. Correct equivalent units and appropriate
   rounding are acceptable.
2. **Quarter versus year:** Q4 revenue of $90.007B must not be confused with
   full-year FY26 revenue of $331.839B, even though both appear in the same release.
3. **Accounting basis:** Q02's GAAP net income of $38.458B differs from its
   non-GAAP $30.875B. Q20's GAAP $35.766B differs from non-GAAP $35.286B.
4. **Metric definition:** Q05 is an annualized revenue run rate, not recognized
   annual revenue. Q11 compares reportable segments; Azure growth alone is not
   the Intelligent Cloud segment growth rate.
5. **Corpus-relative time:** “Latest quarter” means Q4 FY26 for this frozen
   corpus. That answer is not permanently valid after adding newer reports.
6. **Qualitative answers:** For Q13 and Q14, accept supported paraphrases and
   examples. Do not require an answer to repeat every example in a broad reference.
7. **Clarification:** Keep Q19 separate from ordinary answerable questions.
   A clearly stated, source-supported assumption is also acceptable under the
   submitted review policy.
8. **Evidence alternatives:** Q02's recorded verification covers page 1 only.
   Q07–Q09 explicitly do not certify all alternative page mappings. Q04's review
   reports verification of pages 2, 4, 8 and 12; Q16 reports pages 7 and 66.
   Do not describe unaudited alternatives as human-verified retrieval ground truth.

## Conclusion and evaluation status

The submitted reference review records **19 accepts and one wording correction**.
It identifies material fixes to the legacy benchmark and establishes the
reviewer's intended financial-answer rubric, subject to the evidence scope
above.

This is a reference review report, not a scorecard for model-generated answers.
The matched 60-response comparison is a separate execution. Its blinded
answer judgments are still needed before reporting supported-answer accuracy,
wrong-period/unit rates, unsupported answers or cost per supported correct
answer. This report alone does not establish that V1 outperforms another method.
