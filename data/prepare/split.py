import csv, hashlib, re, sys
from collections import Counter, defaultdict
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import StratifiedGroupKFold

CASES = Path(sys.argv[1])
OUT = Path(sys.argv[2])
NEAR_DUPLICATE = 0.9
MIN_TEXT = 50
SEED = 13


def mask(text):
    text = re.sub(r"\b[A-ZƏÖÜÇŞĞİ][a-zəöüçşğı]+\b", "N", text)
    return re.sub(r"\d+", "0", text)


def groups_of(rows):
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    sim = cosine_similarity(TfidfVectorizer(ngram_range=(1, 2)).fit_transform([mask(r["text"]) for r in rows]))
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if sim[i, j] > NEAR_DUPLICATE or rows[i]["doc_sha256"] == rows[j]["doc_sha256"]:
                parent[root(i)] = root(j)
    names = {}
    return [names.setdefault(root(i), f"g{len(names):03d}") for i in range(len(rows))]


def pick_test_fold(labels, groups):
    best = None
    for seed in range(SEED, SEED + 50):
        folds = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=seed).split(labels, labels, groups)
        for _, test_idx in folds:
            covered = {labels[i] for i in test_idx}
            if covered == set(labels):
                return set(test_idx), seed
            best = best or (set(test_idx), seed)
    return best


def main():
    rows = list(csv.DictReader(open(CASES, encoding="utf-8")))
    texted = [r for r in rows if len(r["text"]) >= MIN_TEXT]
    handwritten = [r for r in rows if len(r["text"]) < MIN_TEXT]
    groups = groups_of(texted)
    labels = [r["label"] for r in texted]
    test_idx, seed = pick_test_fold(labels, groups)

    out = []
    for i, r in enumerate(texted):
        out.append({"case_key": f"{r['category']}/{r['case']}", "label": r["label"], "group": groups[i],
                    "split": "test" if i in test_idx else "train"})
    for r in handwritten:
        out.append({"case_key": f"{r['category']}/{r['case']}", "label": r["label"], "group": "",
                    "split": "handwritten"})
    out.sort(key=lambda r: (r["split"], r["case_key"]))

    train_groups = {r["group"] for r in out if r["split"] == "train"}
    test_groups = {r["group"] for r in out if r["split"] == "test"}
    assert not train_groups & test_groups, "a group is on both sides"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    test_lines = sorted(f"{r['case_key']},{r['label']}" for r in out if r["split"] == "test")
    print("seed", seed)
    print("test sha256", hashlib.sha256("\n".join(test_lines).encode("utf-8")).hexdigest())
    per = defaultdict(Counter)
    for r in out:
        per[r["label"]][r["split"]] += 1
    for label in sorted(per):
        print(label, dict(per[label]))


if __name__ == "__main__":
    main()
