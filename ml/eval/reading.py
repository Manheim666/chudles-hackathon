import base64, csv, json, re, sys, time, unicodedata, urllib.request
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from handwritten import OLLAMA, PROMPT, images_of

STRICT_PROMPT = ("Bu şəkildə Azərbaycan dilində, latın əlifbası ilə (ə, ı, ö, ü, ç, ş, ğ) əl ilə yazılmış məktub var. "
                 "Mətni söz-söz, sətir-sətir köçür. Kiril hərflərindən istifadə etmə. "
                 "Heç nə əlavə etmə, izah vermə. Oxunmayan sözü [?] ilə göstər.")
LONG_SIDE = 1600

VARIANTS = {
    "gemma4": ("gemma4:e4b", PROMPT, False),
    "gemma4_strict": ("gemma4:e4b", STRICT_PROMPT, False),
    "gemma4_strict_opencv": ("gemma4:e4b", STRICT_PROMPT, True),
    "qwen25vl_strict": ("qwen2.5vl:7b", STRICT_PROMPT, False),
    "qwen25vl_strict_opencv": ("qwen2.5vl:7b", STRICT_PROMPT, True),
}


def is_qr_code(image_bytes):
    gray = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
    return bool(cv2.QRCodeDetector().detect(gray)[0])


def clean_page(image_bytes):
    gray = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
    ink = cv2.threshold(cv2.GaussianBlur(gray, (5, 5), 0), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    points = cv2.findNonZero(cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)))
    if points is not None:
        x, y, w, h = cv2.boundingRect(points)
        pad = 20
        gray = gray[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
    scale = LONG_SIDE / max(gray.shape)
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    return cv2.imencode(".png", gray)[1].tobytes()


def read_page(model, prompt, image_bytes):
    body = json.dumps({"model": model, "prompt": prompt, "images": [base64.b64encode(image_bytes).decode()],
                       "stream": False, "think": False, "options": {"temperature": 0}}).encode()
    request = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as response:
        return json.loads(response.read())["response"].strip()


def comparable(text):
    text = unicodedata.normalize("NFC", text).lower().replace("[?]", " ")
    return re.sub(r"\s+", " ", text).strip()


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def character_error_rate(guess, truth):
    guess, truth = comparable(guess), comparable(truth)
    return edit_distance(guess, truth) / max(1, len(truth))


def main():
    data, roles_path, cache_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    only = sys.argv[4].split(",") if len(sys.argv) > 4 else list(VARIANTS)
    roles = {r["case_key"]: r["role"] for r in csv.DictReader(open(roles_path, encoding="utf-8"))}
    manifest = list(csv.DictReader(open(data / "manifest.csv", encoding="utf-8")))
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}

    for variant in only:
        model, prompt, opencv = VARIANTS[variant]
        for key in roles:
            if f"{variant}|{key}" in cache:
                continue
            category, case = key.split("/", 1)
            doc = next(m for m in manifest if m["category"] == category and m["case"] == case and m["role"] == "document")
            start = time.time()
            pages = [clean_page(p) if opencv else p for p in images_of(data / doc["file"]) if not (opencv and is_qr_code(p))]
            cache[f"{variant}|{key}"] = {"text": "\n".join(read_page(model, prompt, p) for p in pages),
                                         "seconds": round(time.time() - start, 1)}
            cache_path.write_text(json.dumps(cache, ensure_ascii=False))
            print(f"{variant} {key} {cache[f'{variant}|{key}']['seconds']}s", flush=True)

    references = data / "handwritten_reference"
    for variant in only:
        rates, seconds = [], []
        for key, role in roles.items():
            reference = references / f"{key.replace('/', '_')}.txt"
            if role != "dev" or not reference.exists() or not reference.read_text(encoding="utf-8").strip():
                continue
            rates.append(character_error_rate(cache[f"{variant}|{key}"]["text"], reference.read_text(encoding="utf-8")))
            seconds.append(cache[f"{variant}|{key}"]["seconds"])
        if rates:
            print(f"{variant:24} dev CER {np.mean(rates):.1%} over {len(rates)} letters, median {np.median(seconds):.0f}s per letter")


if __name__ == "__main__":
    main()
