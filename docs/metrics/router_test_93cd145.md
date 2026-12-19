# Router results on the frozen test set

Commit `93cd145`, test set sha256 `71631b8d2f064fbc85188ab44deb05fa4ef9488b987cade062cf5faa4bb91d22`, scored once with `ml/eval/score_test.py`.
Classifier: TF-IDF + logistic regression (group-weighted), threshold 0.7; LLM: gemma4:e4b via Ollama with 4 retrieved examples; a letter goes to Karguzar when that answer and a zero-shot answer disagree.
Labels are the topic map in `data/prepare/label_cases.py` (an assumption, not BSU's real routing).

## Frozen test set, digital letters (56 letters)

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.486 / 87.5% |
| Cascade: macro-F1 / accuracy | 0.666 / 91.1% |
| Routed automatically | 96% (54) |
| Accuracy of automatic routes | 94.4% |
| Sent to Karguzar | 2 (4%), of them really wrong: 2 |
| Sent to LLM | 28 |
| Median seconds per letter | 1.92 |

```
              precision    recall  f1-score   support

  BEYNELXALQ       1.00      1.00      1.00         3
         ELM       0.33      1.00      0.50         1
     KADRLAR       1.00      1.00      1.00        28
     MALIYYE       0.00      0.00      0.00         1
       QEBUL       1.00      0.71      0.83         7
      TEDRIS       0.87      1.00      0.93        13
       UMUMI       0.50      0.33      0.40         3

    accuracy                           0.91        56
   macro avg       0.67      0.72      0.67        56
weighted avg       0.91      0.91      0.90        56
```

## Handwritten letters not used for tuning, read by gemma4 (10 letters)

| Measure | Value |
|---|---|
| Classifier only: macro-F1 / accuracy | 0.360 / 40.0% |
| Cascade: macro-F1 / accuracy | 0.717 / 70.0% |
| Routed automatically | 70% (7) |
| Accuracy of automatic routes | 85.7% |
| Sent to Karguzar | 3 (30%), of them really wrong: 2 |
| Sent to LLM | 10 |
| Median seconds per letter | 5.72 |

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

## How far to trust these numbers

The digital test set was scored four times today (commits 9eb8fec, 97efc29, a91e5ea, 93cd145) while the review rule changed. The rule itself was chosen on train cross-validation, but the choice to keep plain gemma4 reading for handwritten letters was made after looking at the handwritten test errors of a91e5ea. Treat the handwritten number as optimistic. Ten letters is also too few for a stable percentage: one letter is 10 points.
