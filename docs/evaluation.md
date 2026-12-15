# Retrieval and answer evaluation

The original benchmark contains 49 hand-labeled questions across five hiking areas. Twelve were used during development. The initial comparison below used the other 37 cases. Of those, 25 have an expected passage and 12 require the assistant to abstain or refer the visitor to current notices.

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

## Five-source expansion

The coverage split adds ten questions about the new sources and one asking whether a Linville Falls overlook trail is open today. The original corpus produced seven abstentions and three unrelated citations on the ten answerable questions in hybrid mode. With the additional notes, both vector and hybrid search returned the expected facts and citations on all ten and referred the conditions question to official notices.

All 49 original questions still produced the expected final outcome in the public app's hybrid evidence mode. On the original test split, hybrid ranked the expected passage first on 23 of 25 answerable cases, down from 24. The campsite-registration passage moved to second place, and the evidence check still selected it. These results describe the labeled questions in this repository.

The optional local Qwen writer cited the expected passage on all ten new questions. It passed nine literal fact checks. It correctly identified Little Pinnacle as higher and omitted the two elevations the benchmark also looks for.

Run `python evaluate.py --split coverage` to reproduce the expansion check.

## Eight-area expansion

Adding 42 reviewed passages across 23 new official sources (69 sources and 119 passages total) brought the thinner state parks and wilderness areas closer to parity while preserving all earlier splits. The `expansion` split adds 16 answerable questions across all eight areas plus 4 live-conditions and unsupported checks.

Both vector and hybrid search scored 16/16 on hit@1, hit@3, and expected facts, and 4/4 on referrals and abstentions. All 12 `dev`, 37 `test`, and 11 `coverage` cases kept their prior outcomes (including 25/25 supported answers and 12/12 referrals/abstentions on `test`).

Run `python evaluate.py --split expansion` to reproduce these checks.

## Four-area Tier 1 expansion

Adding New River Gorge, Shining Rock & Black Balsam, Mount Mitchell, and Stone Mountain brought the snapshot to 12 areas, 94 sources, and 151 reviewed passages. The `tier1` split adds 12 answerable questions across the four new areas plus 4 live-conditions checks and 2 unsupported questions.

Both vector and hybrid search scored 12/12 on hit@1, hit@3, and expected facts, and 5/6 on referrals and abstentions. Both modes answered the unsupported snowshoe-rental question at Mount Mitchell with the summit parking note (`mitchell-parking`) because the query overlapped on `summit`. All prior splits (`dev`, `test`, `coverage`, and `expansion`) kept their exact previous outcomes.

Run `python evaluate.py --split tier1` to reproduce these checks.
