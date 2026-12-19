import csv, hashlib, os, re, shutil, subprocess, sys, tempfile, unicodedata, zlib
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ARCHIVES = {
    "76-165-ƏRİZƏLƏR.rar": ("erizeler", ""),
    "ƏMR.rar": ("emr", "ƏMR/ƏMR/"),
    "Vətəndaş.rar": ("vetendas", "Vətəndaş/"),
    "Xidməti məlumat.rar": ("xidmeti_melumat", "Xidməti məlumat/"),
}
nfc = lambda s: unicodedata.normalize("NFC", s)


def listing(rar):
    out = subprocess.run(["7z", "l", "-slt", str(rar)], capture_output=True, text=True, check=True).stdout
    items, cur = [], {}
    for line in out.splitlines():
        if " = " in line:
            k, v = line.split(" = ", 1)
            cur[k] = v
        elif not line.strip() and cur:
            items.append(cur)
            cur = {}
    if cur:
        items.append(cur)
    return [i for i in items if "CRC" in i and "D" not in i.get("Attributes", "")]


def case_parts(category, rel):
    parts = rel.split("/")
    if category == "emr":
        return parts[0] + "/" + parts[1], parts[2:]
    return parts[0], parts[1:]


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def role(category, name):
    if category == "erizeler" and name == "qnv.docx":
        return "registry_record"
    if category == "emr" and name.startswith("dms.bsu.edu.az"):
        return "registry_record"
    if category == "vetendas" and name.endswith(".pdf"):
        return "registry_record"
    return "document"


rows = []
for rar_name, (category, strip) in ARCHIVES.items():
    rar = SRC / "Sənədlərin yönləndirilməsi" / rar_name
    expected = listing(rar)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["7z", "x", "-y", f"-o{tmp}", str(rar)], capture_output=True, check=True)
        for item in expected:
            rel = nfc(item["Path"])
            assert rel.startswith(strip), rel
            case, inner = case_parts(category, rel[len(strip):])
            dest = OUT / category / case / inner[-1]
            assert not dest.exists(), f"name clash: {dest}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = (Path(tmp) / item["Path"]).read_bytes()
            assert f"{zlib.crc32(data):08X}" == item["CRC"].upper(), rel
            assert len(data) == int(item["Size"]), rel
            dest.write_bytes(data)
            rows.append({
                "category": category,
                "case": case,
                "file": str(dest.relative_to(OUT)),
                "role": role(category, inner[-1]),
                "kind": dest.suffix.lstrip(".").lower(),
                "subfolder_in_archive": "/".join(inner[:-1]),
                "archive": rar_name,
                "path_in_archive": rel,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })

extra = SRC / "Dərs keyfiyyəti"
for f in sorted(extra.iterdir()):
    dest = OUT / "ders_keyfiyyeti" / nfc(f.name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, dest)
    data = dest.read_bytes()
    rows.append({"category": "ders_keyfiyyeti", "case": "", "file": str(dest.relative_to(OUT)), "role": "document",
                 "kind": dest.suffix.lstrip(".").lower(), "subfolder_in_archive": "", "archive": "",
                 "path_in_archive": nfc(f.name), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

rows.sort(key=lambda r: (r["category"], natural(r["case"]), r["role"] != "document", natural(r["file"])))
with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "files written")
