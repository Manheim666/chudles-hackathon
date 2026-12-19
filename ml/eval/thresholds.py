import csv, json, sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ML / "train"))
from compare import FOLDS, load_train
from router import ask_llm, departments, similar_examples, train

CLASSIFIER_TARGET = 0.95
LLM_TARGET = 0.90


def lowest_threshold(confidence, correct, target):
    for t in np.unique(confidence):
        auto = confidence >= t
        if correct[auto].mean() >= target:
            return float(t)
    return 1.01


def classifier_out_of_fold(texts, labels, groups):
    proba_max, guess = np.zeros(len(labels)), np.empty(len(labels), dtype=object)
    folds = StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups)
    for fit, held in folds:
        bundle = train([texts[i] for i in fit], labels[fit], [groups[i] for i in fit])
        proba = bundle["model"].predict_proba([texts[i] for i in held])
        proba_max[held], guess[held] = proba.max(1), np.array(bundle["labels"])[proba.argmax(1)]
    return proba_max, guess


def llm_without_own_group(texts, labels, groups, keys, cache_path):
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    depts = departments()
    for i, key in enumerate(keys):
        if key in cache:
            continue
        others = [j for j in range(len(texts)) if groups[j] != groups[i]]
        bundle = train([texts[j] for j in others], labels[others], [groups[j] for j in others])
        try:
            cache[key] = list(ask_llm(texts[i], similar_examples(bundle, texts[i]), depts))
        except (OSError, ValueError, KeyError):
            cache[key] = [None, 0.0]
        cache_path.write_text(json.dumps(cache, ensure_ascii=False))
    return np.array([cache[k][0] for k in keys], dtype=object), np.array([cache[k][1] for k in keys])


def main():
    cases, split, cache_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    texts, labels, groups = load_train(cases, split)
    keys = [r["case_key"] for r in csv.DictReader(open(split, encoding="utf-8")) if r["split"] == "train"]
    proba_max, guess = classifier_out_of_fold(texts, labels, groups)
    classifier_threshold = lowest_threshold(proba_max, guess == labels, CLASSIFIER_TARGET)
    for t in (0.5, 0.6, 0.7, 0.8):
        a = proba_max >= t
        print(f"  classifier threshold {t:.2f}: routes {a.mean():5.0%}, accuracy {(guess[a] == labels[a]).mean():6.1%}")
    auto = proba_max >= classifier_threshold
    print(f"train letters {len(labels)}, {FOLDS}-fold out-of-fold classifier; target accuracy: classifier {CLASSIFIER_TARGET:.0%}, LLM {LLM_TARGET:.0%}")
    print(f"classifier threshold {classifier_threshold:.3f}: routes {auto.mean():.0%}, accuracy {(guess[auto] == labels[auto]).mean():.1%}")

    llm_label, llm_confidence = llm_without_own_group(texts, labels, groups, keys, cache_path)
    rest = ~auto
    correct = llm_label[rest] == labels[rest]
    llm_threshold = lowest_threshold(llm_confidence[rest], correct, LLM_TARGET)
    llm_auto = llm_confidence[rest] >= llm_threshold
    print(f"LLM on the other {rest.sum()} letters: accuracy {correct.mean():.1%}; all 170: {(llm_label == labels).mean():.1%}")
    print(f"LLM threshold {llm_threshold:.3f}: routes {llm_auto.mean():.0%} of them, accuracy {correct[llm_auto].mean():.1%}, "
          f"Karguzar gets {(~llm_auto).sum()} ({(~correct[~llm_auto]).sum()} of them wrong)")
    for t in (0.5, 0.7, 0.8, 0.9, 0.95, 0.99):
        a = llm_confidence[rest] >= t
        print(f"  LLM threshold {t:.2f}: routes {a.mean():5.0%}, accuracy {correct[a].mean() if a.any() else float('nan'):6.1%}")
    final = np.where(auto, guess, llm_label)
    review = rest.copy()
    review[rest] = ~llm_auto
    print(f"cascade: auto-routed {(~review).mean():.0%}, accuracy of auto routes {(final[~review] == labels[~review]).mean():.1%}")


if __name__ == "__main__":
    main()
