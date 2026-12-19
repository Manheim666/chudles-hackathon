import json, re, sys, time, urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from compare import CANDIDATES, FOLDS, load_synthetic, load_train

OLLAMA = "http://localhost:11434/api/generate"
MODEL = "gemma4:e4b"
MAX_CHARS = 3000
TAXONOMY = Path(__file__).resolve().parents[2] / "taxonomy.yaml"


def departments():
    text = TAXONOMY.read_text(encoding="utf-8")
    return re.findall(r"- code: (\w+)\n\s+name: (.+)\n\s+description: (.+)", text)


def prompt(letter, depts):
    lines = "\n".join(f"{code}: {name}. {desc}" for code, name, desc in depts)
    return (f"Universitetə daxil olan məktubu düzgün şöbəyə yönləndir. Şöbələr:\n{lines}\n\n"
            f"Məktub:\n{letter[:MAX_CHARS]}\n\nYalnız şöbə kodunu JSON kimi qaytar.")


def ask(letter, depts):
    schema = {"type": "object", "properties": {"department": {"type": "string", "enum": [d[0] for d in depts]}},
              "required": ["department"]}
    body = json.dumps({"model": MODEL, "prompt": prompt(letter, depts), "format": schema, "stream": False, "think": False,
                       "options": {"temperature": 0}}).encode()
    request = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(json.loads(response.read())["response"])["department"]


def llm_answers(keys, texts, cache_path):
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    depts = departments()
    for i, (key, text) in enumerate(zip(keys, texts)):
        if key not in cache:
            start = time.time()
            cache[key] = ask(text, depts)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False))
            print(f"{i + 1}/{len(keys)} {key} -> {cache[key]} ({time.time() - start:.1f}s)", flush=True)
    return np.array([cache[k] for k in keys], dtype=object)


def main():
    cases, split, corpus, cache_path = (Path(a) for a in sys.argv[1:5])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    keys = [r.split(",")[0] for r in split.read_text(encoding="utf-8").splitlines()[1:] if r.split(",")[3] == "train"]
    extra_texts, extra_labels = load_synthetic(corpus)
    size = Counter(groups)

    pred, conf = np.empty(len(labels), dtype=object), np.zeros(len(labels))
    for train_idx, test_idx in StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups):
        weights = np.array([1 / size[groups[i]] for i in train_idx] + [1.0] * len(extra_labels))
        model = CANDIDATES["tfidf_words_lr"]().fit(np.concatenate([texts[train_idx], extra_texts]),
                                                   np.concatenate([labels[train_idx], extra_labels]),
                                                   logisticregression__sample_weight=weights)
        proba = model.predict_proba(texts[test_idx])
        pred[test_idx], conf[test_idx] = model.classes_[proba.argmax(1)], proba.max(1)

    llm = llm_answers(keys, list(texts), cache_path)
    print(f"\n{'router':34} {'macroF1':>8} {'acc':>6} {'LLM calls':>10}")
    print(f"{'classifier only':34} {f1_score(labels, pred, average='macro'):8.3f} {(pred == labels).mean():6.3f} {0:10d}")
    print(f"{'LLM only':34} {f1_score(labels, llm, average='macro'):8.3f} {(llm == labels).mean():6.3f} {len(labels):10d}")
    for threshold in (0.5, 0.6, 0.7, 0.8, 0.9):
        cascade = np.where(conf >= threshold, pred, llm)
        print(f"{f'cascade, classifier if conf>={threshold}':34} {f1_score(labels, cascade, average='macro'):8.3f} "
              f"{(cascade == labels).mean():6.3f} {int((conf < threshold).sum()):10d}")


if __name__ == "__main__":
    main()
