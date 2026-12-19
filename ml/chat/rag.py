import json, math, re, sys, unicodedata, urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ingest import chunk_folder

OLLAMA = "http://localhost:11434"
EMBED_MODEL = "bge-m3"
TOP_K = 5
RRF_K = 60


def tokens(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).lower())


def bm25_scores(query, documents, k1=1.5, b=0.75):
    docs = [Counter(tokens(d)) for d in documents]
    average = sum(sum(d.values()) for d in docs) / len(docs)
    frequency = Counter(term for d in docs for term in d)
    scores = []
    for d in docs:
        length, score = sum(d.values()), 0.0
        for term in set(tokens(query)):
            if term in d:
                idf = math.log(1 + (len(docs) - frequency[term] + 0.5) / (frequency[term] + 0.5))
                score += idf * d[term] * (k1 + 1) / (d[term] + k1 * (1 - b + b * length / average))
        scores.append(score)
    return scores


def ollama(path, payload, timeout=600):
    request = urllib.request.Request(f"{OLLAMA}{path}", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def embed(texts):
    return ollama("/api/embed", {"model": EMBED_MODEL, "input": texts})["embeddings"]


def build_index(folders):
    chunks = [c for folder in folders for c in chunk_folder(folder)]
    for chunk, vector in zip(chunks, embed([c["text"] for c in chunks])):
        chunk["vector"] = vector
    return chunks


def retrieve(index, question, k=TOP_K):
    query = embed([question])[0]
    dense = [sum(a * b for a, b in zip(query, c["vector"])) for c in index]
    sparse = bm25_scores(question, [c["text"] for c in index])
    fused = [0.0] * len(index)
    for scores in (dense, sparse):
        for rank, i in enumerate(sorted(range(len(index)), key=lambda i: -scores[i])):
            fused[i] += 1 / (RRF_K + rank + 1)
    return [index[i] for i in sorted(range(len(index)), key=lambda i: -fused[i])[:k]]


SYSTEM = ("Sən Bakı Dövlət Universitetinin rəsmi sənədləri üzrə köməkçisən. Yalnız verilən mənbələrə əsaslanaraq "
          "Azərbaycan dilində qısa və dəqiq cavab ver. Hər fikrin sonunda istifadə etdiyin mənbənin nömrəsini "
          "kvadrat mötərizədə yaz, məsələn [2]. Cavab mənbələrdə yoxdursa, yalnız bunu yaz: "
          "\"Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım.\"")
NO_THINK = {"qwen3": " /no_think"}
NOT_FOUND = "Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım."


def answer(index, question, model):
    found = retrieve(index, question)
    sources = "\n\n".join(f"[{i}] ({c['title']}; {c['section']})\n{c['text']}" for i, c in enumerate(found, 1))
    reply = ollama("/api/chat", {"model": model, "stream": False, "think": False, "options": {"temperature": 0, "num_ctx": 6144},
                                 "messages": [{"role": "system", "content": SYSTEM},
                                              {"role": "user", "content": f"Mənbələr:\n\n{sources}\n\nSual: {question}" + NO_THINK.get(model.split(":")[0], "")}]})
    text = re.sub(r"<think>.*?</think>", "", reply["message"]["content"], flags=re.DOTALL).strip()
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(found)})
    return {"answer": text, "found": NOT_FOUND.rstrip(".") not in text and bool(cited),
            "sources": [{"n": n, "document": found[n - 1]["document"], "title": found[n - 1]["title"],
                         "section": found[n - 1]["section"], "excerpt": found[n - 1]["text"][:600]} for n in cited],
            "retrieved": [c["document"] for c in found]}


def main():
    out, folders = Path(sys.argv[1]), [Path(f) for f in sys.argv[2:]]
    index = build_index(folders)
    out.write_text(json.dumps(index, ensure_ascii=False))
    print(f"{len(index)} chunks from {len({c['document'] for c in index})} documents -> {out}")


if __name__ == "__main__":
    main()
