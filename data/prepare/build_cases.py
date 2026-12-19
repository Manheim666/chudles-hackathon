import csv, re, subprocess, sys, unicodedata, zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "organizer_data")
nfc = lambda s: unicodedata.normalize("NFC", s)


def docx_text(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')


def pdf_text(path, mode="-layout"):
    return subprocess.run(["pdftotext", mode, str(path), "-"], capture_output=True, text=True, check=True).stdout


def text_of(path):
    is_pdf = path.read_bytes()[:5] == b"%PDF-"
    return nfc(pdf_text(path) if is_pdf else docx_text(path))


def clean(t):
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()


REGISTRY_MARKERS = ("Qeydiyyat məlumatları", "Kimə ünvanlanıb", "Hardan və kimdən daxil olub")
STAMP = re.compile(r"(?:Bakı Dövlət Universiteti\s*\n\s*)?Sənədin qeydiyyat nömrəsi:?[^\n]*|https?://mail\.google\.com\S*|\b\d-\d{2}-\d{2}/[\w\-/əƏ]+")


def is_registry_text(t):
    return sum(m in t for m in REGISTRY_MARKERS) >= 2


def strip_after_registration(t):
    return clean(STAMP.sub("", t))


def layout_field(t, key):
    m = re.search(re.escape(key) + r"[ \t]+(.+?)(?:[ \t]{3,}|$)", t, re.M)
    return m.group(1).strip() if m else ""


def line_after(lines, key):
    return lines[lines.index(key) + 1] if key in lines and lines.index(key) + 1 < len(lines) else ""


def summary_block(t):
    m = re.search(r"Sənədin qısa məzmunu\s*\n(.+?)\n\s*(?:Qoşma sənəd|Faylın adı)", t, re.S)
    return clean(m.group(1)) if m else ""


def record_fields(category, path):
    if category == "erizeler":
        lines = [l.strip() for l in text_of(path).splitlines() if l.strip()]
        return {"doc_type": line_after(lines, "Müraciətin növü"), "topic": line_after(lines, "Mövzu"),
                "subtopic": "", "summary": line_after(lines, "Sənədin qısa məzmunu"),
                "deadline": "", "registered": line_after(lines, "Qeydiyyat tarixi")[:10]}
    t = text_of(path)
    if category == "emr":
        return {"doc_type": layout_field(t, "Sənədin növü"), "topic": layout_field(t, "Mövzu"), "subtopic": "",
                "summary": summary_block(t), "deadline": "", "registered": layout_field(t, "Qeydiyyat tarixi")[:10]}
    topic = layout_field(t, "Mövzu / Alt mövzu")
    main, _, sub = topic.partition("/")
    if layout_field(t, "Mövzu / Alt mövzu") and not sub and not main:
        main = ""
    return {"doc_type": layout_field(t, "Müraciətin növü"), "topic": main.strip(), "subtopic": sub.strip(),
            "summary": summary_block(t), "deadline": layout_field(t, "İcra müddəti")[:10],
            "registered": layout_field(t, "Qeydiyyat tarixi")[:10]}


def file_topic(name):
    return re.sub(r"\s*\d+$", "", Path(name).stem).strip()


def main():
    rows = list(csv.DictReader(open(ROOT / "manifest.csv", encoding="utf-8")))
    cases = defaultdict(list)
    for r in rows:
        if r["category"] != "ders_keyfiyyeti":
            cases[(r["category"], r["case"])].append(r)
    out = []
    for (category, case), files in cases.items():
        docs = [f for f in files if f["role"] == "document"]
        recs = [f for f in files if f["role"] == "registry_record"]
        fields = record_fields(category, ROOT / recs[0]["file"]) if recs else {}
        seen, texts = set(), []
        for f in docs:
            if f["sha256"] in seen:
                continue
            seen.add(f["sha256"])
            t = clean(text_of(ROOT / f["file"]))
            if not is_registry_text(t):
                texts.append(strip_after_registration(t))
        name_topic = case.split("/")[-1] if category == "emr" else file_topic(docs[0]["file"])
        out.append({"category": category, "case": case, "name_topic": re.sub(r"\s*\d+$", "", name_topic),
                    **{k: fields.get(k, "") for k in ("doc_type", "topic", "subtopic", "summary", "deadline", "registered")},
                    "doc_sha256": "|".join(sorted(f["sha256"] for f in docs)),
                    "text": "\n\n".join(texts)})
    with open(ROOT / "cases.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(len(out), "cases")


if __name__ == "__main__":
    main()
