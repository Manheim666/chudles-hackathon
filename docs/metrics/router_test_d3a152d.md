# Router results on the frozen test set

Commit `d3a152d`, test set sha256 `71631b8d2f064fbc85188ab44deb05fa4ef9488b987cade062cf5faa4bb91d22`, scored once with `ml/eval/score_test.py`.
Classifier: TF-IDF + logistic regression (group-weighted), threshold 0.5; LLM: gemma4:e4b via Ollama, one call with 4 retrieved examples; a letter goes to Karguzar when its confidence is below 0.99.
Labels are the topic map in `data/prepare/label_cases.py` (an assumption, not BSU's real routing).

## Frozen test set, digital letters (56 letters)

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.486 / 87.5% |
| Cascade: macro-F1 / accuracy | 0.703 / 92.9% |
| Routed automatically | 93% (52) |
| Accuracy of automatic routes | 94.2% |
| Sent to Karguzar | 4 (7%), of them really wrong: 1 |
| Sent to LLM | 12 |
| Median seconds per letter | 0.00 |

```
              precision    recall  f1-score   support

  BEYNELXALQ       1.00      1.00      1.00         3
         ELM       0.50      1.00      0.67         1
     KADRLAR       1.00      1.00      1.00        28
     MALIYYE       0.00      0.00      0.00         1
       QEBUL       1.00      0.86      0.92         7
      TEDRIS       0.87      1.00      0.93        13
       UMUMI       0.50      0.33      0.40         3

    accuracy                           0.93        56
   macro avg       0.70      0.74      0.70        56
weighted avg       0.92      0.93      0.92        56
```

## Handwritten letters not used for tuning, read by gemma4 (10 letters)

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.360 / 40.0% |
| Cascade: macro-F1 / accuracy | 0.717 / 70.0% |
| Routed automatically | 40% (4) |
| Accuracy of automatic routes | 100.0% |
| Sent to Karguzar | 6 (60%), of them really wrong: 3 |
| Sent to LLM | 10 |
| Median seconds per letter | 0.90 |

```
              precision    recall  f1-score   support

         ELM       1.00      1.00      1.00         1
     KADRLAR       1.00      0.50      0.67         2
       QEBUL       1.00      0.50      0.67         2
      TEDRIS       0.75      0.75      0.75         4
       UMUMI       0.33      1.00      0.50         1

    accuracy                           0.70        10
   macro avg       0.82      0.75      0.72        10
weighted avg       0.83      0.70      0.72        10
```
