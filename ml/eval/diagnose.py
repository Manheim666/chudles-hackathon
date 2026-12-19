import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from compare import CANDIDATES, FOLDS, load_train


def cross_validate(texts, labels, groups, weight_groups):
    pred = np.empty(len(labels), dtype=object)
    size = Counter(groups)
    for train_idx, test_idx in StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups):
        weights = np.array([1 / size[groups[i]] if weight_groups else 1.0 for i in train_idx])
        model = CANDIDATES["tfidf_words_lr"]()
        model.fit(texts[train_idx], labels[train_idx],
                  logisticregression__sample_weight=weights)
        pred[test_idx] = model.predict(texts[test_idx])
    return pred


def main():
    cases, split = (Path(a) for a in sys.argv[1:3])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    for name, weight in {"no weights": False, "group weights": True}.items():
        pred = cross_validate(texts, labels, groups, weight)
        print(f"\n== {name}: macro-F1 {f1_score(labels, pred, average='macro'):.3f}")
        print(classification_report(labels, pred, zero_division=0, digits=2))
        order = sorted(set(labels))
        print("confusion (rows true, cols predicted):", " ".join(o[:6] for o in order))
        for o, row in zip(order, confusion_matrix(labels, pred, labels=order)):
            print(f"{o[:10]:10}", " ".join(f"{v:6d}" for v in row))


if __name__ == "__main__":
    main()
