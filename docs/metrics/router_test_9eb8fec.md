# Router results on the frozen test set

Commit `9eb8fec`, test set sha256 `71631b8d2f064fbc85188ab44deb05fa4ef9488b987cade062cf5faa4bb91d22`, scored once with `ml/eval/score_test.py`.
Classifier: TF-IDF + logistic regression (group-weighted), threshold 0.7; LLM: gemma4:e4b via Ollama, threshold 0.9; below both goes to Karguzar.
Labels are the topic map in `data/prepare/label_cases.py` (an assumption, not BSU's real routing).

## Frozen test set, digital letters (56 letters)

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.486 / 87.5% |
| Cascade: macro-F1 / accuracy | 0.746 / 94.6% |
| Routed automatically | 100% (56) |
| Accuracy of automatic routes | 94.6% |
| Sent to Karguzar | 0 (0%), of them really wrong: 0 |
| Sent to LLM | 28 |
| Median seconds per letter | 0.72 |

```
              precision    recall  f1-score   support

  BEYNELXALQ       1.00      1.00      1.00         3
         ELM       0.50      1.00      0.67         1
     KADRLAR       1.00      1.00      1.00        28
     MALIYYE       0.00      0.00      0.00         1
       QEBUL       1.00      0.86      0.92         7
      TEDRIS       0.93      1.00      0.96        13
       UMUMI       0.67      0.67      0.67         3

    accuracy                           0.95        56
   macro avg       0.73      0.79      0.75        56
weighted avg       0.94      0.95      0.94        56
```

## Handwritten letters, read by gemma4 vision (15 letters)

Seconds below exclude reading the image: gemma4 took 21 to 180 s per letter to transcribe (median 43 s, `ml/eval/handwritten.py`). The test set is small: MALIYYE and ELM have one letter each, so their scores carry little weight.

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.406 / 46.7% |
| Cascade: macro-F1 / accuracy | 0.840 / 80.0% |
| Routed automatically | 87% (13) |
| Accuracy of automatic routes | 84.6% |
| Sent to Karguzar | 2 (13%), of them really wrong: 1 |
| Sent to LLM | 15 |
| Median seconds per letter | 2.35 |

```
              precision    recall  f1-score   support

         ELM       1.00      1.00      1.00         1
     KADRLAR       1.00      1.00      1.00         3
       QEBUL       0.50      0.33      0.40         3
      TEDRIS       0.75      0.86      0.80         7
       UMUMI       1.00      1.00      1.00         1

    accuracy                           0.80        15
   macro avg       0.85      0.84      0.84        15
weighted avg       0.78      0.80      0.79        15
```
