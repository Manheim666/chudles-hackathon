import json, sys, time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from compare import CANDIDATES, FOLDS, load_train

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from router import ask_llm as ask, departments

def llm_answers(keys, texts, cache_path):
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    depts = departments()
    for i, (key, text) in enumerate(zip(keys, texts)):
        if key not in cache:
            start = time.time()
            cache[key] = ask(text, [], depts)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False))
            print(f"{i + 1}/{len(keys)} {key} -> {cache[key]} ({time.time() - start:.1f}s)", flush=True)
    return np.array([cache[k][0] for k in keys], dtype=object), np.array([cache[k][1] for k in keys])


def main():
    cases, split, cache_path = (Path(a) for a in sys.argv[1:4])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    keys = [r.split(",")[0] for r in split.read_text(encoding="utf-8").splitlines()[1:] if r.split(",")[3] == "train"]
    size = Counter(groups)

    pred, second, conf = np.empty(len(labels), dtype=object), np.empty(len(labels), dtype=object), np.zeros(len(labels))
    for train_idx, test_idx in StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups):
        weights = np.array([1 / size[groups[i]] for i in train_idx])
        model = CANDIDATES["tfidf_words_lr"]().fit(texts[train_idx], labels[train_idx],
                                                   logisticregression__sample_weight=weights)
        proba = model.predict_proba(texts[test_idx])
        order = np.argsort(-proba, axis=1)
        pred[test_idx], conf[test_idx] = model.classes_[order[:, 0]], proba.max(1)
        second[test_idx] = model.classes_[order[:, 1]]

    llm, llm_conf = llm_answers(keys, list(texts), cache_path)
    print(f"\n{'router':40} {'macroF1':>8} {'acc':>6} {'LLM':>5}")
    print(f"{'classifier only':40} {f1_score(labels, pred, average='macro'):8.3f} {(pred == labels).mean():6.3f} {0:5d}")
    print(f"{'LLM only':40} {f1_score(labels, llm, average='macro'):8.3f} {(llm == labels).mean():6.3f} {len(labels):5d}")

    def policy(name, clf_cut, to_human):
        use_llm = conf < clf_cut
        final = np.where(use_llm, llm, pred)
        human = use_llm & to_human
        auto = ~human
        print(f"{name:40} auto {auto.mean():5.0%}  auto-accuracy {(final[auto] == labels[auto]).mean():5.1%}  "
              f"Karguzar {human.sum():3d} ({human.mean():4.0%}), of them really wrong {(final[human] != labels[human]).sum():3d}  "
              f"LLM calls {use_llm.sum():3d}")

    print()
    in_top2 = (llm == pred) | (llm == second)
    policy("clf 0.5 + disagreement", 0.5, ~in_top2)
    for clf_cut in (0.5, 0.7):
        for llm_cut in (0.5, 0.7, 0.9):
            policy(f"clf {clf_cut} + LLM conf {llm_cut}", clf_cut, llm_conf < llm_cut)
    policy("clf 0.7 + LLM 0.7 + disagreement", 0.7, (llm_conf < 0.7) | ~in_top2)

if __name__ == "__main__":
    main()
