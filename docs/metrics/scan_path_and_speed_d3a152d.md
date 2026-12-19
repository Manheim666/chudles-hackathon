# Scan path, thresholds and speed

Commit `d3a152d` (router) on top of the `back` pipeline. Measured 2026-12-19 on the lead's laptop (RTX 3050 6 GB, Ollama 0.40.22, gemma4:e4b). Every number below comes from a run on this machine.

## Thresholds (chosen on the 170 training letters, not on the test set)

`ml/eval/thresholds.py`: classifier probabilities out-of-fold (3-fold group CV); LLM answers with retrieval that leaves out the letter's own near-duplicate group. Rule: lowest threshold whose automatic routes reach the target accuracy (classifier 95%, LLM 90%).

| Stage | Threshold | Routes | Accuracy of those routes |
|---|---|---|---|
| Classifier | 0.5 (0.497) | 61% of 170 | 95.2% |
| LLM, one few-shot call, on the other 66 | 0.99 (0.992) | 71% of 66 | 91.5% |
| Both | | 89% of 170 | 94.0% |

On the same 67 hard letters a zero-shot call was right 74.6% of the time against 77.3% for few-shot, so the router keeps the four retrieved examples. gemma3:4b zero-shot on all 170: 67.1% against gemma4:e4b 78.2%, both about 0.5 s per call warm.

## Scans (15 organizer scans: 12 handwritten, 3 typed)

Tesseract `aze+eng` on the page (long side 1600 px, one thread): mean word confidence 89.8 to 92.4 on the 3 typed letters, 29.5 to 48.4 on the 12 handwritten ones. Below 60 the page images go to gemma4:e4b, which writes one sentence on the request and then the department code (one call).

| Split (`data/splits/handwritten_dev.csv`) | Letters | Right department suggested | Routed automatically | Of those right | Sent to Karguzar |
|---|---|---|---|---|---|
| dev | 5 | 4 | 3 | 3 | 2 |
| test | 10 | 8 | 4 | 4 | 6 |

The vision prompt was changed once after a code-only prompt got 4 of the 12 handwritten letters right; that comparison looked at all 12, so the test row is not fully untouched. The 0.99 threshold was set on the training letters and checked on dev (the one wrong dev answer had 0.966). Median OCR + routing time: 5.1 s (dev), 4.4 s (test).

## Encoder instead of TF-IDF

bge-m3 embeddings + logistic regression against TF-IDF + logistic regression, 3-fold group CV on the 170 training letters, three seeds: macro-F1 0.596 / 0.573 / 0.614 against 0.549 / 0.485 / 0.529. Embedding one letter took 811 ms median (p90 1752 ms) with gemma4:e4b loaded, so bge-m3 runs mostly on the CPU. That is over the 300 ms budget, so the router keeps TF-IDF.

## Time to routed status (backend pipeline, `process()` end to end)

Before (`main` + #130): every letter waited for the extraction call, then the router (two LLM calls when unsure), then the dərkənar.

| Letter | Before: routed after | After: routed after | After: fields and dərkənar done |
|---|---|---|---|
| Digital PDF, cold model | 16.2 s | 0.33 s | 20.5 s |
| Digital PDF, warm | 8.3 s | 0.05 s | 6.1 s |
| Digital .docx, warm | 4.7 s | 0.02 to 0.08 s | 4.8 to 5.3 s |
| Typed scan PDF, warm | 13.3 s | 4.1 s | 11.1 s |
| Handwritten scan PDF, warm | 10.1 s, wrong path (Tesseract noise classified) | 5.5 s | 13.7 s |
| Handwritten photo in .docx, warm | failed: no text | 6.9 s | 15.0 s |

Student portal template letters (7, `lms`): the classifier is below 0.5 on all of them, so each goes to the one LLM call: 0.44 to 1.08 s warm; 5 routed, 2 to Karguzar.
