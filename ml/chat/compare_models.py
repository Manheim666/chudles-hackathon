import json, re, statistics, sys, time, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag import NOT_FOUND, TOP_K, answer, build_index, retrieve


def fold(text):
    return unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower().replace("–", "-")


def contains(text, fact):
    return re.search(rf"(?<![\w]){re.escape(fold(fact))}(?![\d])", fold(text)) is not None


def score(item, result):
    refused = NOT_FOUND.lower().rstrip(".") in result["answer"].lower()
    if item["kind"] == "out_of_scope":
        return {"correct": refused, "cited": refused}
    return {"correct": not refused and all(contains(result["answer"], f) for f in item["facts"]),
            "cited": any(s["document"] in item["documents"] for s in result["sources"])}


def main():
    questions_path, out, split = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    models, folders = sys.argv[4].split(","), [Path(f) for f in sys.argv[5:]]
    questions = [q for q in json.loads(questions_path.read_text(encoding="utf-8")) if q["split"] == split]
    index = build_index(folders, folders[0].parent / "index_cache.json")
    inside = [q for q in questions if q["kind"] != "out_of_scope"]
    hits = sum(any(c["document"] in q["documents"] for c in retrieve(index, q["question"])) for q in inside)
    report = [f"{len(index)} chunks; retrieval: a right document is in the top {TOP_K} for {hits}/{len(inside)} {split} questions", "",
              "| Model | Right answers | Cites a right document | Refuses out of scope | Median seconds |", "|---|---|---|---|---|"]
    details = {}
    for model in models:
        rows, seconds = [], []
        for item in questions:
            start = time.time()
            result = answer(index, item["question"], model)
            seconds.append(time.time() - start)
            rows.append({**item, **result, **score(item, result)})
            print(f"{model} {item['id']} {rows[-1]['correct']!s:5} {seconds[-1]:.1f}s", flush=True)
        ins = [r for r in rows if r["kind"] != "out_of_scope"]
        outs = [r for r in rows if r["kind"] == "out_of_scope"]
        report.append(f"| {model} | {sum(r['correct'] for r in ins)}/{len(ins)} | {sum(r['cited'] for r in ins)}/{len(ins)} "
                      f"| {sum(r['correct'] for r in outs)}/{len(outs)} | {statistics.median(seconds):.1f} |")
        details[model] = rows
    out.write_text(json.dumps(details, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
