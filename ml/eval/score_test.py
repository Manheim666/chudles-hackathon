import csv, hashlib, json, subprocess, sys, time
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, f1_score

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ML / "train"))
from compare import load_train, normalize
from router import route, train

REPO = ML.parent
READING = "gemma4"


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def evaluate(name, keys, texts, labels, bundle):
    results, seconds = [], []
    for key, text in zip(keys, texts):
        start = time.time()
        results.append(route(bundle, text))
        seconds.append(time.time() - start)
        print(f"{name} {key}: {results[-1]['source']} {results[-1]['label']} {results[-1]['confidence']}", flush=True)
    labels = np.array(labels)
    final = np.array([r["label"] for r in results])
    classifier = np.array([r["top_k"][0]["label"] for r in results])
    review = np.array([r["needs_review"] for r in results])
    auto = ~review
    lines = [
        f"## {name} ({len(labels)} letters)",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Classifier only: macro-F1 / accuracy | {f1_score(labels, classifier, average='macro'):.3f} / {accuracy_score(labels, classifier):.1%} |",
        f"| Cascade: macro-F1 / accuracy | {f1_score(labels, final, average='macro'):.3f} / {accuracy_score(labels, final):.1%} |",
        f"| Routed automatically | {auto.mean():.0%} ({auto.sum()}) |",
        f"| Accuracy of automatic routes | {(final[auto] == labels[auto]).mean():.1%} |",
        f"| Sent to Karguzar | {review.sum()} ({review.mean():.0%}), of them really wrong: {(final[review] != labels[review]).sum()} |",
        f"| Sent to LLM | {sum(r['source'] == 'llm' for r in results)} |",
        f"| Median seconds per letter | {np.median(seconds):.2f} |",
        "",
        "```",
        classification_report(labels, final, zero_division=0, digits=2).rstrip(),
        "```",
        "",
    ]
    return lines


def main():
    data, split = Path(sys.argv[1]), Path(sys.argv[2])
    if git("status", "--porcelain", "ml", "data", "taxonomy.yaml"):
        sys.exit("commit ml/, data/ and taxonomy.yaml first, so the numbers belong to a commit")
    commit = git("rev-parse", "--short", "HEAD")

    texts, labels, groups = load_train(data / "cases_labelled.csv", split)
    bundle = train(texts, labels, groups)
    bundle["commit"] = commit
    (ML / "models").mkdir(exist_ok=True)
    joblib.dump(bundle, ML / "models" / "router.joblib")

    rows = list(csv.DictReader(open(split, encoding="utf-8")))
    text = {f"{r['category']}/{r['case']}": r["text"] for r in csv.DictReader(open(data / "cases_labelled.csv", encoding="utf-8"))}
    test = [r for r in rows if r["split"] == "test"]
    test_hash = hashlib.sha256("\n".join(sorted(f"{r['case_key']},{r['label']}" for r in test)).encode()).hexdigest()
    reading = json.loads((data / "reading_cache.json").read_text(encoding="utf-8"))
    hand = {key.split("|", 1)[1]: value["text"] for key, value in reading.items() if key.startswith(READING + "|")}
    tuning = {r["case_key"] for r in csv.DictReader(open(split.parent / "handwritten_dev.csv", encoding="utf-8")) if r["role"] == "dev"}
    held = [r for r in rows if r["split"] == "handwritten" and r["case_key"] not in tuning]

    report = [f"# Router results on the frozen test set", "",
              f"Commit `{commit}`, test set sha256 `{test_hash}`, scored once with `ml/eval/score_test.py`.",
              f"Classifier: TF-IDF + logistic regression (group-weighted), threshold {bundle['classifier_threshold']}; "
              f"LLM: {bundle['llm_model']} via Ollama, one call with 4 retrieved examples; a letter goes to Karguzar when its confidence is below {bundle['llm_threshold']}.",
              "Labels are the topic map in `data/prepare/label_cases.py` (an assumption, not BSU's real routing).", ""]
    report += evaluate("Frozen test set, digital letters", [r["case_key"] for r in test],
                       [normalize(text[r["case_key"]]) for r in test], [r["label"] for r in test], bundle)
    report += evaluate(f"Handwritten letters not used for tuning, read by {READING}", [r["case_key"] for r in held],
                       [normalize(hand[r["case_key"]]) for r in held], [r["label"] for r in held], bundle)
    out = REPO / "docs" / "metrics" / f"router_test_{commit}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(report), encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
