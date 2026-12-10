# Retrieval and answer evaluation

The benchmark contains 49 hand-labeled questions across five hiking areas. Twelve were used during development. The initial comparison below used the other 37 cases. Of those, 25 have an expected passage and 12 require the assistant to abstain or refer the visitor to current notices.

## First pass on the held-out questions

| Search | Correct passage at rank 1 | Correct passage in top 3 | Answer with expected passage and facts | Appropriate abstention or referral |
|---|---:|---:|---:|---:|
| Vector | 25/25 | 25/25 | 25/25 | 11/12 |
| Hybrid | 24/25 | 25/25 | 24/25 | 11/12 |

The vector baseline ranked the right passage first on every answerable question. Hybrid retained top-three recall, but moved the water-treatment passage above the campsite-setback passage for a question about pitching a tent near a stream. Both methods initially answered a ticket-refund question with an Old Rag ticket rule that did not mention refunds.

During development, a drone-license price question also retrieved a related rule that gave no price. The answer path now checks whether a candidate supplies price or refund evidence when requested, and examines up to three candidates before abstaining. [Initial per-question results](../eval/first_pass.json)

## Release regression run

The table uses the same 37 cases after those two held-out failures informed code changes. It measures whether the repairs worked on known cases. Fresh questions are needed for another independent estimate.

| Mode | Correct passage at rank 1 | Correct passage in top 3 | Expected passage and facts | Appropriate abstention or referral | Resolvable citations among answers |
|---|---:|---:|---:|---:|---:|
| vector | 25/25 | 25/25 | 25/25 | 12/12 | 25/25 |
| hybrid | 24/25 | 25/25 | 25/25 | 12/12 | 25/25 |
| hybrid + Qwen | 24/25 | 25/25 | 25/25 | 12/12 | 25/25 |

## What the checks measure

Hit@1 and hit@3 use the accepted passage IDs for each answerable question. Answer correctness also checks for the labeled key facts in the displayed answer. Literal text checks can undercount a faithful paraphrase. For the other cases, the expected action distinguishes an unsupported question from one that calls for current conditions.

Of 25 answers returned with the local writer enabled, 3 displayed a generated draft after number and bidirectional entailment checks. All three reproduced the wording of the selected note when compared case-insensitively. The other 22 displayed a reviewed field note. A resolvable citation confirms that its passage exists in the corpus. It does not establish that the answer is complete or that the source still reflects current conditions.

[Release per-question results](../eval/release.json) · [Development results](../eval/development.json) · [Labeled questions and expected facts](../eval/questions.tsv)
