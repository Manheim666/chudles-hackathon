import csv, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "organizer_data")

NAME_RULES = {
    "KADRLAR": ["İşə qəbul"],
    "QEBUL": ["Qəbul qaydası", "Qəbul qaydasi", "Qəbula yazilma", "Magisturatura qəbul", "Doktorantura qəbul", "Qəbul", "Attestat"],
    "TEDRIS": ["Arayış", "Diplom", "Diplom məlumatları", "Transkriptin təqdim edilməsi", "Fənn sillabusu", "Təcrübə",
               "Təkrar ali təhsil", "Əlavə təhsil", "Dil kursları"],
    "BEYNELXALQ": ["Mübadilə proqramı", "Konfrans"],
    "ELM": ["Doktorantura xitam", "Elmi tədqiqat", "Müdafiə", "Plagiat"],
    "MALIYYE": ["Müavinət"],
    "UMUMI": ["Məlumat", "İstək", "Təklif", "Məktub", "Elmi kitabxana", "Kitabxana məlumat"],
}
NAME_TO_DEPT = {n.lower(): d for d, names in NAME_RULES.items() for n in names}
ORDER_TYPE = {"kadr": "KADRLAR", "tədris": "TEDRIS"}
SERVICE_NOTES = {
    "1": ("TEDRIS", "interactive lesson"), "10": ("TEDRIS", "interactive lesson"), "19": ("TEDRIS", "open lesson"),
    "2": ("BEYNELXALQ", "research trip abroad"), "14": ("BEYNELXALQ", "research trip abroad"),
    "4": ("BEYNELXALQ", "event abroad"), "12": ("BEYNELXALQ", "event abroad"),
    "6": ("UMUMI", "external fund information"), "16": ("UMUMI", "external fund information"),
    "8": ("UMUMI", "forum invitation"), "18": ("UMUMI", "reply to forum invitation"),
}


def label(r):
    if r["category"] == "erizeler":
        return "KADRLAR", "staff application: " + r["topic"]
    if r["category"] == "emr":
        return ORDER_TYPE[r["doc_type"].lower()], "order type: " + r["doc_type"]
    if r["category"] == "vetendas":
        if "kadr" in r["subtopic"].lower():
            return "KADRLAR", "subtopic: " + r["subtopic"]
        if "maliyyə" in r["subtopic"].lower():
            return "MALIYYE", "subtopic: " + r["subtopic"]
        dept = NAME_TO_DEPT.get(r["name_topic"].lower())
        return (dept, "file topic: " + r["name_topic"]) if dept else ("", "no rule")
    dept, why = SERVICE_NOTES[r["case"]]
    return dept, "hand label: " + why


rows = list(csv.DictReader(open(ROOT / "cases.csv", encoding="utf-8")))
for r in rows:
    r["label"], r["label_rule"] = label(r)
taxonomy = Path(__file__).resolve().parents[2] / "taxonomy.yaml"
codes = set(re.findall(r"^\s*- code: (\w+)", taxonomy.read_text(encoding="utf-8"), re.M))
unknown = {r["label"] for r in rows} - codes
assert not unknown, f"labels missing from taxonomy.yaml: {unknown}"
with open(ROOT / "cases_labelled.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(Counter(r["label"] or "(unlabelled)" for r in rows).most_common())
print("unlabelled:", [(r["category"], r["case"], r["name_topic"]) for r in rows if not r["label"]])
