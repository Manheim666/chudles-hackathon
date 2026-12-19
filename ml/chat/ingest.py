import json, re, subprocess, tempfile, unicodedata, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import openpyxl

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TEXT_TAGS = {W + "t", "{http://schemas.openxmlformats.org/officeDocument/2006/math}t"}
MAX_WORDS = 180
WINDOW_WORDS = 120
OVERLAP_WORDS = 30
QUESTION_LEAD = re.compile(r"^(?:[*●•\-\s]+|sual\s*\d+\s*[:.]\s*)+", re.IGNORECASE)
NUMBERED_HEADING = re.compile(r"^\d+\.\s+\S")


def clean(text):
    text = unicodedata.normalize("NFC", text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def windows(words):
    if len(words) <= MAX_WORDS:
        return [words]
    step = WINDOW_WORDS - OVERLAP_WORDS
    return [words[i:i + WINDOW_WORDS] for i in range(0, max(1, len(words) - OVERLAP_WORDS), step)]


def docx_blocks(path):
    body = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml")).find(W + "body")
    for element in body:
        if element.tag == W + "p":
            style = element.find(f"{W}pPr/{W}pStyle")
            text = clean("".join(t.text or "" for t in element.iter() if t.tag in TEXT_TAGS))
            if text:
                yield ("heading" if style is not None and "heading" in style.get(W + "val", "").lower() else "text"), text
        elif element.tag == W + "tbl":
            for row in element.iter(W + "tr"):
                cells = [clean("".join(t.text or "" for t in cell.iter() if t.tag in TEXT_TAGS)) for cell in row.iter(W + "tc")]
                if any(cells):
                    yield "text", " | ".join(c for c in cells if c)


def is_question(text):
    bare = QUESTION_LEAD.sub("", text).strip(" *")
    return bare.endswith("?") and len(bare.split()) <= 30


def readme_topics(folder):
    readme = Path(folder) / "README.md"
    if not readme.exists():
        return {}
    rows = re.findall(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|", readme.read_text(encoding="utf-8"), re.MULTILINE)
    return {name: clean(topic) for name, topic in rows}


def docx_chunks(path, title=None):
    blocks = list(docx_blocks(path))
    if blocks and not is_question(blocks[0][1]) and len(blocks[0][1].split()) <= 8:
        title = title or blocks[0][1]
        blocks = blocks[1:]
    title = title or path.stem.replace("_", " ")
    units, heading, current = [], "", None
    for kind, text in blocks:
        bare = QUESTION_LEAD.sub("", text).strip(" *")
        if kind == "heading" or NUMBERED_HEADING.match(text) and len(text.split()) <= 8:
            heading, current = bare, None
            continue
        if is_question(text) or current is None:
            current = {"section": " — ".join(x for x in (heading, bare if is_question(text) else "") if x) or title,
                       "lines": []}
            units.append(current)
        current["lines"].append(bare)
    chunks = []
    for unit in units:
        for part in windows(" ".join(unit["lines"]).split()):
            prefix = f"{title}. {heading_of(unit['section'])}".rstrip(". ")
            chunks.append({"document": path.name, "title": title, "section": unit["section"],
                           "text": f"{prefix}\n{' '.join(part)}"})
    return chunks


def heading_of(section):
    return section.split(" — ")[0] if " — " in section else ""


def faculty_chunks(path):
    rows = [r for r in openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True) if any(r)]
    by_faculty = {}
    for faculty, programme in (r[:2] for r in rows[1:]):
        if faculty and programme:
            by_faculty.setdefault(clean(str(faculty)), []).append(clean(str(programme)))
    title = "Fakültələr və bakalavriat ixtisasları"
    return [{"document": path.name, "title": title, "section": f"{faculty} fakültəsi",
             "text": f"{title}. {faculty} fakültəsinin bakalavriat ixtisasları: {', '.join(programmes)}."}
            for faculty, programmes in by_faculty.items()]


def masters_chunks(path):
    rows = [r for r in openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True) if any(r)]
    title = "2026-2027-ci tədris ili üçün magistratura ixtisasları və ixtisaslaşmaları"
    groups, group, programme = [], "", None
    for number, code, name, faculty in (tuple(r[:4]) + (None,) * (4 - len(r[:4])) for r in rows[1:]):
        name = clean(str(name)) if name else ""
        if number and not code and not name:
            group = clean(str(number))
            continue
        if code:
            programme = {"group": group, "code": str(code), "name": name, "items": []}
            groups.append(programme)
            if faculty:
                programme["items"].append(f"{name} ({clean(str(faculty))})")
        elif programme and name:
            programme["items"].append(f"{name} ({clean(str(faculty))})" if faculty else name)
    return [{"document": path.name, "title": title, "section": f"{p['code']} {p['name']}",
             "text": f"{title}. {p['group']}. İxtisas {p['code']} {p['name']}. "
                     f"İxtisaslaşmalar və fakültələr: {'; '.join(p['items']) or p['name']}."}
            for p in groups]


def pdf_chunks(path):
    text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
    lines = [re.sub(r"\s{2,}", " | ", l.strip()) for l in unicodedata.normalize("NFC", text).splitlines()]
    lines = [l for l in lines if l.strip(" |_")]
    title, sections, heading, body = lines[0] if lines else path.stem, [], "", []
    for line in lines[1:]:
        if re.match(r"^(\d\.\s+\S.*|ƏLAVƏ.*)$", line):
            if body:
                sections.append((heading, body))
            heading, body = line.strip(" |"), []
        else:
            body.append(line)
    if body:
        sections.append((heading, body))
    return [{"document": path.name, "title": title, "section": heading or title,
             "text": f"{title}. {heading}\n{' '.join(part)}"}
            for heading, body in sections for part in windows(" ".join(body).split())]


def jsonl_chunks(path):
    chunks = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "messages" in row:
            turns = {m["role"]: clean(m["content"]) for m in row["messages"]}
            meta = row.get("metadata", {})
            chunks.append({"document": path.name, "title": turns["user"], "section": meta.get("kateqoriya", ""),
                           "text": f"{turns['user']}\n{turns['assistant']}", "url": (meta.get("mənbələr") or [""])[0]})
        elif "mətn" in row:
            title = clean(row.get("başlıq", path.stem))
            chunks.append({"document": path.name, "title": title, "section": title,
                           "text": f"{title}\n{clean(row['mətn'])}", "url": (row.get("mənbələr") or [""])[0]})
    return chunks


def chunk_folder(folder):
    if Path(folder).suffix == ".zip":
        with tempfile.TemporaryDirectory() as target:
            zipfile.ZipFile(folder).extractall(target)
            return chunk_folder(target)
    chunks = []
    for path in sorted(Path(folder).rglob("*")):
        topics = readme_topics(path.parent)
        if path.suffix == ".xlsx":
            chunks += masters_chunks(path) if "magistr" in path.name else faculty_chunks(path)
        elif path.suffix == ".docx":
            chunks += docx_chunks(path, topics.get(path.name))
        elif path.suffix == ".pdf":
            chunks += pdf_chunks(path)
        elif path.suffix == ".jsonl":
            chunks += jsonl_chunks(path)
    return chunks
