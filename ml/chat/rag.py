import json, math, re, subprocess, sys, unicodedata, urllib.request
from collections import Counter
from pathlib import Path

OLLAMA = "http://localhost:11434"
EMBED_MODEL = "bge-m3"
CHUNK_WORDS = 120
OVERLAP_WORDS = 30
TOP_K = 4
RRF_K = 60
HEADING = re.compile(r"^\s*(\d\.\s+\S.*|ƏLAVƏ.*)$")


def pdf_lines(pdf):
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    lines = (re.sub(r"\s{2,}", " | ", line.strip()) for line in unicodedata.normalize("NFC", text).splitlines())
    return [line for line in lines if line.strip(" |_")]


def sections(lines):
    title, body = "", []
    for line in lines:
        if HEADING.match(line):
            if body:
                yield title, body
            title, body = line.strip(" |"), []
        else:
            body.append(line)
    if body:
        yield title, body


def chunk_document(pdf):
    chunks = []
    for title, body in sections(pdf_lines(pdf)):
        words = " ".join(body).split()
        for start in range(0, max(1, len(words) - OVERLAP_WORDS), CHUNK_WORDS - OVERLAP_WORDS):
            chunks.append({"source": pdf.name, "section": title,
                           "text": f"{title}\n{' '.join(words[start:start + CHUNK_WORDS])}".strip()})
    return chunks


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


def build_index(pdfs):
    chunks = [c for pdf in pdfs for c in chunk_document(pdf)]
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
NOT_FOUND = "Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım."


def answer(index, question, model):
    found = retrieve(index, question)
    sources = "\n\n".join(f"[{i}] ({c['source']}, {c['section']})\n{c['text']}" for i, c in enumerate(found, 1))
    reply = ollama("/api/chat", {"model": model, "stream": False, "think": False, "options": {"temperature": 0},
                                 "messages": [{"role": "system", "content": SYSTEM},
                                              {"role": "user", "content": f"Mənbələr:\n\n{sources}\n\nSual: {question}"}]})
    text = reply["message"]["content"].strip()
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(found)})
    return {"answer": text, "sources": [{"n": n, "source": found[n - 1]["source"], "section": found[n - 1]["section"],
                                         "text": found[n - 1]["text"]} for n in cited],
            "retrieved": [c["section"] for c in found]}


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    index = build_index(sorted(folder.glob("**/*.pdf")))
    out.write_text(json.dumps(index, ensure_ascii=False))
    print(f"{len(index)} chunks from {len({c['source'] for c in index})} documents -> {out}")


if __name__ == "__main__":
    main()
