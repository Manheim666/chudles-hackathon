import json, re, statistics, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag import NOT_FOUND, answer, build_index

HERE = Path(__file__).resolve().parent


def score(item, result):
    text = result["answer"].lower()
    refused = NOT_FOUND.lower().rstrip(".") in text
    if item.get("out_of_scope"):
        return {"correct": refused, "cited": True, "retrieved": True}
    cited_sections = [s["section"] for s in result["sources"]]
    return {"correct": not refused and any(re.search(rf"(?<![\d\w]){re.escape(f.lower())}(?![\d])", text) for f in item["facts"]),
            "cited": any(s.startswith(p) for s in cited_sections for p in item["sections"]),
            "retrieved": any(s.startswith(p) for s in result["retrieved"] for p in item["sections"])}


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    models = sys.argv[3].split(",")
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    index = build_index(sorted(folder.glob("**/*.pdf")))
    report = ["| Model | Right answers (in scope) | Cites the right section | Refuses out of scope | Median seconds |",
              "|---|---|---|---|---|"]
    details = {}
    for model in models:
        rows, seconds = [], []
        for item in questions:
            start = time.time()
            result = answer(index, item["q"], model)
            seconds.append(time.time() - start)
            rows.append({**item, **result, **score(item, result)})
            print(f"{model} {rows[-1]['correct']!s:5} {item['q'][:60]}", flush=True)
        inside = [r for r in rows if not r.get("out_of_scope")]
        outside = [r for r in rows if r.get("out_of_scope")]
        report.append(f"| {model} | {sum(r['correct'] for r in inside)}/{len(inside)} | {sum(r['cited'] for r in inside)}/{len(inside)} "
                      f"| {sum(r['correct'] for r in outside)}/{len(outside)} | {statistics.median(seconds):.1f} |")
        details[model] = rows
    inside = [q for q in questions if not q.get("out_of_scope")]
    hits = sum(any(s.startswith(p) for s in details[models[0]][i]["retrieved"] for p in q["sections"]) for i, q in enumerate(inside))
    report += ["", f"Retrieval: the right section is in the top 4 for {hits}/{len(inside)} questions (bge-m3 + BM25)."]
    out.write_text(json.dumps(details, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
