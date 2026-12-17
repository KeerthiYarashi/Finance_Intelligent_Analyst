# How to review this study

Open `http://127.0.0.1:8877/` and enter your own name. These are your project
review judgments, not external expert certification. Do not open the blinding
key until you finish the answer review.

## First: reference answers, Q01–Q20

1. Select a question on the left. Its passages are specific to that question;
   Q01 therefore shows Q4 documents, while Q06 spans four quarters.
2. Expand the source passages and use **Open original PDF** to inspect the
   actual table headings and columns. Verify every listed sufficient evidence
   alternative; one invalid alternative can inflate retrieval scores.
3. Check metric, fiscal period, sign, currency and scale. A table headed
   "in millions" means 90,007 is $90.007 billion. Do not use a prior-year,
   annual or non-GAAP column for a quarterly GAAP question.
4. Accept the proposed reference and evidence mapping only if you agree. If
   uncertain, choose **Needs correction**, enter the problem and save. Nothing
   forces you to approve a reference or rely on the AI's audit.

Q12 and Q16 are useful starting points: Q4 release page 2 explicitly says Windows
OEM/Devices revenue **decreased 7%**, and FY25 annual report page 7 has a dividend
table with $0.83 per share and record dates. Q19 needs particular care: the
question omits the metric, so clarification or a clearly stated assumption is
part of the proposed rubric. Flag the proposal if you disagree with its policy.

## Second: blinded answers

Refresh available responses as the run finishes. Each question has three randomly
labeled responses. Read each answer and the sources it actually cites, then
complete all four yes/no fields. Do not use production validator status as gold;
the page hides it along with system names and latency.

| Example | Correct? | Supported? |
| --- | --- | --- |
| Answers the requested metric/period accurately and cites sufficient evidence | Yes | Yes |
| Gives the right number but its cited passages do not support it | Yes | No |
| Gives a number from the wrong quarter or metric | No | No |
| Correctly refuses an unanswerable question, without inventing claims | Yes | Yes |
| Refuses a question whose necessary evidence exists | No | Yes if the refusal makes no unsupported factual claims |

Mark **wrong period** or **wrong unit** separately when the answer actually
contains that error. A missing answer is not automatically a wrong-unit answer.
A mistaken calculation is not evidence-supported merely because its input
numbers appear in a source.

Use these fixed conventions consistently:

- Exact amounts or honest rounding at the source's displayed precision are
  acceptable: $90,007 million and $90.0 billion can represent the same reported
  amount. Do not accept values from another column because they are close.
- Q06 operating margins use operating income divided by revenue, multiplied by
  100. Rounding differences up to 0.1 percentage point are acceptable. Do not
  confuse a percentage-point difference with percent growth.
- Reported YoY growth of 18% and a correctly calculated approximately 17.75%
  from exact reported inputs can both be acceptable where that comparison is
  requested. Quarter-over-quarter growth is a different calculation.
- Multi-quarter answers must cover every requested quarter. A comparison that
  provides only one quarter is incomplete.
- Qualitative answers may paraphrase the sources. Accept other supported risk
  examples or strategy descriptions when the question is broad; flag reference
  evidence mappings that exclude a valid alternative.
- Unsupported added claims can make an otherwise correct main figure fail
  support. Explain disputed claims in the note field.

If you make a mistake, save a new review; the latest event is used, and the
previous event remains in the audit trail. Keep both reference and answer
reviews honest even if one system performs worse than expected.

The final report requires 20 accepted references and 60 answer reviews. A
publication-mode export refuses incomplete review. These historical questions
remain a development retest; human review does not turn them into unseen data.
