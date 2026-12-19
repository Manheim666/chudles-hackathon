import base64, csv, hashlib, json, sys, time, urllib.request, zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
from compare import CANDIDATES, load_synthetic, load_train, normalize

OLLAMA = "http://localhost:11434/api/generate"
MODEL = "gemma4:e4b"
PROMPT = ("Bu şəkildə əl ilə yazılmış Azərbaycan dilində məktub var. Mətni olduğu kimi, sətir-sətir köçür. "
          "Heç nə əlavə etmə, izah vermə. Oxunmayan sözü [?] ilə göstər.")


def images_of(docx):
    seen, out = set(), []
    with zipfile.ZipFile(docx) as z:
        for name in sorted(z.namelist()):
            if name.startswith("word/media/"):
                data = z.read(name)
                if hashlib.sha256(data).hexdigest() not in seen:
                    seen.add(hashlib.sha256(data).hexdigest())
                    out.append(data)
    return out


def transcribe(image):
    body = json.dumps({"model": MODEL, "prompt": PROMPT, "images": [base64.b64encode(image).decode()],
                       "stream": False, "think": False, "options": {"temperature": 0}}).encode()
    request = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read())["response"].strip()


def main():
    data, split, corpus, out = (Path(a) for a in sys.argv[1:5])
    manifest = list(csv.DictReader(open(data / "manifest.csv", encoding="utf-8")))
    held = [r for r in csv.DictReader(open(split, encoding="utf-8")) if r["split"] == "handwritten"]

    texts, labels, _ = load_train(data / "cases_labelled.csv", split)
    extra_texts, extra_labels = load_synthetic(corpus)
    model = CANDIDATES["tfidf_words_lr"]().fit(np.concatenate([texts, extra_texts]), np.concatenate([labels, extra_labels]))

    rows = []
    for case in held:
        category, key = case["case_key"].split("/", 1)
        doc = next(m for m in manifest if m["category"] == category and m["case"] == key and m["role"] == "document")
        start = time.time()
        text = "\n".join(transcribe(img) for img in images_of(data / doc["file"]))
        proba = model.predict_proba([normalize(text)])[0]
        guess = model.classes_[proba.argmax()]
        rows.append({"case_key": case["case_key"], "label": case["label"], "guess": guess,
                     "confidence": round(float(proba.max()), 3), "seconds": round(time.time() - start, 1),
                     "chars": len(text), "transcript": text})
        print(f"{case['case_key']:28} {case['label']:10} -> {guess:10} {proba.max():.2f} {rows[-1]['seconds']:6.1f}s {len(text):5} chars")

    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"correct {sum(r['label'] == r['guess'] for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
