import csv, sys, unicodedata
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import StackingClassifier, VotingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.svm import LinearSVC

FOLDS = 3


def normalize(text):
    return unicodedata.normalize("NFC", text).lower()


def load_train(cases, split):
    text = {f"{r['category']}/{r['case']}": r["text"] for r in csv.DictReader(open(cases, encoding="utf-8"))}
    rows = [r for r in csv.DictReader(open(split, encoding="utf-8")) if r["split"] == "train"]
    return [normalize(text[r["case_key"]]) for r in rows], np.array([r["label"] for r in rows]), [r["group"] for r in rows]


def load_synthetic(corpus):
    texts, labels = [], []
    for row in csv.DictReader(open(Path(__file__).resolve().parents[2] / "data/synthetic/elm_letters.csv", encoding="utf-8")):
        texts.append(normalize(row["text"]))
        labels.append(row["label"])
    for name in ("labels.csv", "test_labels.csv"):
        for row in csv.DictReader(open(corpus / name, encoding="utf-8")):
            if row["kind"] == "letter" and row["label_department"] == "MALIYYE":
                body = (corpus / row["file"]).read_text(encoding="utf-8")
                body = body.replace("SİNTETİK / SYNTHETIC", "").replace("#", "").replace("*", "")
                texts.append(normalize(body))
                labels.append("MALIYYE")
    return np.array(texts, dtype=object), np.array(labels)


def words():
    return TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)


def words_and_chars():
    return FeatureUnion([("w", words()), ("c", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True))])


def lr():
    return LogisticRegression(C=10, max_iter=2000, class_weight="balanced")


def svm():
    return CalibratedClassifierCV(LinearSVC(C=1, class_weight="balanced"), cv=2)


CANDIDATES = {
    "tfidf_words_lr": lambda: make_pipeline(words(), lr()),
    "tfidf_words_chars_lr": lambda: make_pipeline(words_and_chars(), lr()),
    "tfidf_words_chars_svm": lambda: make_pipeline(words_and_chars(), svm()),
    "tfidf_words_nb": lambda: make_pipeline(words(), ComplementNB(alpha=0.3)),
    "voting_lr_svm_nb": lambda: make_pipeline(words_and_chars(), VotingClassifier(
        [("lr", lr()), ("svm", svm()), ("nb", ComplementNB(alpha=0.3))], voting="soft")),
    "stacking_lr_svm_nb": lambda: make_pipeline(words_and_chars(), StackingClassifier(
        [("lr", lr()), ("svm", svm()), ("nb", ComplementNB(alpha=0.3))], final_estimator=lr(), cv=2)),
}


def coverage_at(confidence, correct, target):
    for t in np.unique(confidence):
        auto = confidence >= t
        if correct[auto].mean() >= target:
            return auto.mean(), t
    return 0.0, None


def main():
    cases, split, corpus = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    texts, labels, groups = load_train(cases, split)
    texts = np.array(texts, dtype=object)
    extra_texts, extra_labels = load_synthetic(corpus)
    print(f"synthetic training letters {len(extra_labels)} (train side of each fold only)")
    folds = list(StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=13).split(texts, labels, groups))
    print(f"train letters {len(labels)}, {FOLDS}-fold CV by group")
    print(f"{'model':24} {'macroF1':>8} {'acc':>6} {'auto@95%':>9} {'auto@90%':>9}")
    for name, build in CANDIDATES.items():
        pred = np.empty(len(labels), dtype=object)
        conf = np.zeros(len(labels))
        for train_idx, test_idx in folds:
            model = build().fit(np.concatenate([texts[train_idx], extra_texts]),
                                np.concatenate([labels[train_idx], extra_labels]))
            proba = model.predict_proba(texts[test_idx])
            pred[test_idx] = model.classes_[proba.argmax(1)]
            conf[test_idx] = proba.max(1)
        correct = pred == labels
        cov95, _ = coverage_at(conf, correct, 0.95)
        cov90, _ = coverage_at(conf, correct, 0.90)
        print(f"{name:24} {f1_score(labels, pred, average='macro'):8.3f} {accuracy_score(labels, pred):6.3f} {cov95:9.0%} {cov90:9.0%}")


if __name__ == "__main__":
    main()
