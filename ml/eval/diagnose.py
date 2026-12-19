import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from compare import CANDIDATES, FOLDS, load_synthetic, load_train


def cross_validate(texts, labels, groups, extra_texts, extra_labels, weight_groups):
    pred = np.empty(len(labels), dtype=object)
    size = Counter(groups)
    for train_idx, test_idx in StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups):
        weights = np.array([1 / size[groups[i]] if weight_groups else 1.0 for i in train_idx] + [1.0] * len(extra_labels))
        model = CANDIDATES["tfidf_words_lr"]()
        model.fit(np.concatenate([texts[train_idx], extra_texts]), np.concatenate([labels[train_idx], extra_labels]),
                  logisticregression__sample_weight=weights)
        pred[test_idx] = model.predict(texts[test_idx])
    return pred


def main():
    cases, split, corpus = (Path(a) for a in sys.argv[1:4])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    syn_texts, syn_labels = load_synthetic(corpus)
    none_texts, none_labels = np.array([], dtype=object), np.array([], dtype=object)

    variants = {
        "no synthetic": (none_texts, none_labels, False),
        "synthetic": (syn_texts, syn_labels, False),
        "synthetic + group weights": (syn_texts, syn_labels, True),
    }
    for name, (et, el, weight) in variants.items():
        pred = cross_validate(texts, labels, groups, et, el, weight)
        print(f"\n== {name}: macro-F1 {f1_score(labels, pred, average='macro'):.3f}")
        print(classification_report(labels, pred, zero_division=0, digits=2))
        order = sorted(set(labels))
        print("confusion (rows true, cols predicted):", " ".join(o[:6] for o in order))
        for o, row in zip(order, confusion_matrix(labels, pred, labels=order)):
            print(f"{o[:10]:10}", " ".join(f"{v:6d}" for v in row))


if __name__ == "__main__":
    main()
