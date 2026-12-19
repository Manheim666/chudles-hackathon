import json, sys, time, urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import f1_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import StratifiedGroupKFold

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML / "train"))
sys.path.insert(0, str(ML))
from compare import CANDIDATES, FOLDS, load_train
from router import LLM_MODEL, OLLAMA, code_confidence, departments

EXAMPLES = 4
EXAMPLE_CHARS = 600
LETTER_CHARS = 2000


def fewshot_prompt(letter, examples, depts):
    lines = "\n".join(f"{code}: {name}. {desc}" for code, name, desc in depts)
    shown = "\n\n".join(f"Nümunə məktub:\n{text[:EXAMPLE_CHARS]}\nŞöbə: {label}" for text, label in examples)
    return (f"Universitetə daxil olan məktubu düzgün şöbəyə yönləndir. Şöbələr:\n{lines}\n\n"
            f"Əvvəl yönləndirilmiş oxşar məktublar:\n\n{shown}\n\n"
            f"Yeni məktub:\n{letter[:LETTER_CHARS]}\n\nYalnız şöbə kodunu JSON kimi qaytar.")


def ask(prompt, depts):
    schema = {"type": "object", "properties": {"department": {"type": "string", "enum": [d[0] for d in depts]}},
              "required": ["department"]}
    body = json.dumps({"model": LLM_MODEL, "prompt": prompt, "format": schema, "stream": False, "think": False,
                       "logprobs": True, "options": {"temperature": 0}}).encode()
    with urllib.request.urlopen(urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"}), timeout=600) as r:
        reply = json.loads(r.read())
    code = json.loads(reply["response"])["department"]
    return code, code_confidence(reply, code)


def main():
    cases, split, cache_path, zero_shot_cache = (Path(a) for a in sys.argv[1:5])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    keys = [r.split(",")[0] for r in split.read_text(encoding="utf-8").splitlines()[1:] if r.split(",")[3] == "train"]
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    zero = json.loads(zero_shot_cache.read_text())
    depts, size = departments(), Counter(groups)

    pred, conf = np.empty(len(labels), dtype=object), np.zeros(len(labels))
    for train_idx, test_idx in StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups):
        model = CANDIDATES["tfidf_words_lr"]().fit(texts[train_idx], labels[train_idx],
                                                   logisticregression__sample_weight=np.array([1 / size[groups[i]] for i in train_idx]))
        proba = model.predict_proba(texts[test_idx])
        pred[test_idx], conf[test_idx] = model.classes_[proba.argmax(1)], proba.max(1)
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(texts[train_idx])
        similarity = cosine_similarity(vectorizer.transform(texts[test_idx]), vectorizer.transform(texts[train_idx]))
        for row, i in enumerate(test_idx):
            if keys[i] in cache:
                continue
            nearest = [train_idx[j] for j in np.argsort(-similarity[row])[:EXAMPLES]]
            start = time.time()
            cache[keys[i]] = ask(fewshot_prompt(texts[i], [(texts[j], labels[j]) for j in nearest], depts), depts)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False))
            print(f"{len(cache)}/{len(keys)} {keys[i]} -> {cache[keys[i]][0]} ({time.time() - start:.1f}s)", flush=True)

    for name, answers in {"LLM zero-shot": zero, "LLM with 4 retrieved examples": cache}.items():
        llm = np.array([answers[k][0] for k in keys], dtype=object)
        llm_conf = np.array([answers[k][1] for k in keys])
        use_llm = conf < 0.7
        final = np.where(use_llm, llm, pred)
        human = use_llm & (llm_conf < 0.9)
        auto = ~human
        print(f"\n{name}: alone macro-F1 {f1_score(labels, llm, average='macro'):.3f} acc {(llm == labels).mean():.3f}")
        print(f"  cascade 0.7/0.9: macro-F1 {f1_score(labels, final, average='macro'):.3f} acc {(final == labels).mean():.3f}, "
              f"auto {auto.mean():.0%} at {(final[auto] == labels[auto]).mean():.1%}, Karguzar {human.sum()} "
              f"(really wrong {(final[human] != labels[human]).sum()})")


if __name__ == "__main__":
    main()
