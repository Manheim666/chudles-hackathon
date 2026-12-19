import hashlib, json, math, re, sys, unicodedata, urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ingest import chunk_folder

OLLAMA = "http://localhost:11434"
EMBED_MODEL = "bge-m3"
TOP_K = 5
RRF_K = 60
KEEP_ALIVE = "30m"
MAX_ANSWER_TOKENS = 400
CHAT_TIMEOUT = 55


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
    return ollama("/api/embed", {"model": EMBED_MODEL, "input": texts, "keep_alive": KEEP_ALIVE})["embeddings"]


def text_key(text):
    return hashlib.sha256(f"{EMBED_MODEL}\n{text}".encode()).hexdigest()


def build_index(folders, cache_path=None):
    chunks = [c for folder in folders for c in chunk_folder(folder)]
    cached = json.loads(cache_path.read_text()) if cache_path and cache_path.exists() else {}
    missing = [c["text"] for c in chunks if text_key(c["text"]) not in cached]
    if missing:
        cached.update(zip(map(text_key, missing), embed(missing)))
        if cache_path:
            cache_path.write_text(json.dumps({text_key(c["text"]): cached[text_key(c["text"])] for c in chunks}))
    for chunk in chunks:
        chunk["vector"] = cached[text_key(chunk["text"])]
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
SMALL_TALK_WORDS = set("salam salamlar aleykum əleyküm hello hi hey necəsən necəsiz necesen necesiz nə var yox "
                       "how are you sağ ol sağol təşəkkür təşəkkürlər çox thanks thank good morning sabahın xeyir "
                       "privet привет как дела спасибо".split())
SMALL_TALK_REPLY = ("Salam! Mən universitetin rəsmi sənədləri üzrə köməkçiyəm. Yataqxana, ödənişlər, qəbul, "
                    "kitabxana və digər mövzularda sualınızı yaza bilərsiniz.")


def is_small_talk(question):
    words = tokens(question)
    return 0 < len(words) <= 6 and set(words) <= SMALL_TALK_WORDS


def answer(index, question, model):
    if is_small_talk(question):
        return {"answer": SMALL_TALK_REPLY, "found": False, "sources": [], "retrieved": []}
    found = retrieve(index, question)
    sources = "\n\n".join(f"[{i}] ({c['title']}; {c['section']})\n{c['text']}" for i, c in enumerate(found, 1))
    reply = ollama("/api/chat", {"model": model, "stream": False, "think": False, "keep_alive": KEEP_ALIVE,
                                 "options": {"temperature": 0, "num_predict": MAX_ANSWER_TOKENS},
                                 "messages": [{"role": "system", "content": SYSTEM},
                                              {"role": "user", "content": f"Mənbələr:\n\n{sources}\n\nSual: {question}" + NO_THINK.get(model.split(":")[0], "")}]},
                   timeout=CHAT_TIMEOUT)
    text = re.sub(r"<think>.*?</think>", "", reply["message"]["content"], flags=re.DOTALL).strip()
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(found)})
    return {"answer": text, "found": NOT_FOUND.rstrip(".") not in text,
            "sources": [{"n": n, "document": found[n - 1]["document"], "title": found[n - 1]["title"],
                         "section": found[n - 1]["section"], "excerpt": found[n - 1]["text"][:600]} for n in cited],
            "retrieved": [c["document"] for c in found]}


def warm_up(model):
    try:
        embed(["salam"])
        ollama("/api/chat", {"model": model, "stream": False, "think": False, "keep_alive": KEEP_ALIVE,
                             "options": {"temperature": 0, "num_predict": 1}, "messages": [{"role": "user", "content": "salam"}]})
    except OSError:
        pass


def main():
    out, folders = Path(sys.argv[1]), [Path(f) for f in sys.argv[2:]]
    index = build_index(folders)
    out.write_text(json.dumps(index, ensure_ascii=False))
    print(f"{len(index)} chunks from {len({c['document'] for c in index})} documents -> {out}")


if __name__ == "__main__":
    main()
