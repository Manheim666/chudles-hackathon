# Chatbot results

Documents: the 12 files the organizers gave for the chatbot topic plus the lecture-evaluation PDF, 130 chunks. Retrieval: bge-m3 embeddings and BM25 joined by reciprocal rank fusion, top 5. Questions: 48 written from the documents by a Claude agent (`organizer_data/chatbot/eval_questions.json`, not in git because the documents may only be used inside the hackathon), split 24 dev and 24 test with seed 7. Each split has 20 answerable and 4 out-of-scope questions. An answer counts as right only if it contains every required fact string.

## Choosing the model on the dev questions

| Model | Right answers | Cites a right document | Refuses out of scope | Median seconds |
|---|---|---|---|---|
| gemma4:e4b | 18/20 | 19/20 | 3/4 | 7.1 |
| gemma3:4b | 12/20 | 16/20 | 1/4 | 13.2 |
| llama3.2:3b | 8/20 | 13/20 | 2/4 | 10.5 |

qwen3:4b was dropped before the run: it kept writing its reasoning in English despite `think: false` and `/no_think`, about 110 s per answer.

## gemma4:e4b on the test questions, scored once

| Measure | Value |
|---|---|
| A right document in the top 5 | 19/20 |
| Right answers (every fact present) | 14/20 |
| Cites a right document | 19/20 |
| Refuses out-of-scope questions | 4/4 |
| Median seconds per answer | 9.2 (the GPU was shared with other jobs) |

Of the 6 misses, one is a format mismatch the scorer does not accept (the answer says 07:00-14:00, the fact string is 07-00), one is a retrieval miss answered with the refusal, and four name some but not all of the required facts. The questions were written by an AI from the same documents, so they are easier than real student questions.
