# ML service

Routes a letter's text to one of the departments in `taxonomy.yaml`.

1. TF-IDF + logistic regression decides when its confidence is at least 0.5.
2. Otherwise gemma4:e4b (Ollama) decides in one call. It sees the 4 most similar labelled training letters as examples. Its confidence is the probability of the department code token.
3. If that confidence is below 0.99, or Ollama fails, `needs_review` is true and the letter goes to the clerk (Karguzar).
4. A scan with no readable text (handwriting) arrives as page images. gemma4:e4b classifies the image directly, with the same 0.99 threshold.

Both thresholds were chosen on the training letters (out-of-fold), not on the test set: run `ml/eval/thresholds.py`.

Results on the frozen test set are in `docs/metrics/`.

## Run

```bash
pip install -r ml/requirements.txt
ollama pull gemma4:e4b
ollama pull bge-m3
# OLLAMA_KEEP_ALIVE (default 24h) keeps the model loaded between letters
CHAT_DOCS="$HOME/Desktop/Mənbəli cavab sistemi (AI çatbot)/BDU_Hakaton_2026_chatbot_data.zip:$HOME/Desktop/Sənədlər/Dərs keyfiyyəti:$HOME/Desktop/bdu_chatbot_dataset" \
  uvicorn --app-dir ml service:app --port 8001
```

The service loads `ml/models/router.joblib` (or the path in `ROUTER_BUNDLE`). The file is not in git, because it holds the text of the organizer training letters (they are the LLM's examples). Do not share it outside the team. Build it on the lead's laptop with `ml/eval/score_test.py` and copy it over.

## Contract (C2)

`POST /classify` with body `{"text": "...", "images": []}`. `text` may be up to 200 000 characters; `images` holds up to 4 base64 page images and is used only when `text` is empty. A request with neither returns 422. Optional `classifier_threshold` and `llm_threshold` (0 to 1) replace the bundle's thresholds for that request; the backend sends the values the admin saved in "Tənzimləmələr". `GET /health` returns the bundle's own thresholds as the defaults.

```json
{
  "label": "QEBUL",
  "name": "Qəbul komissiyası",
  "confidence": 0.97,
  "source": "llm",
  "needs_review": false,
  "top_k": [{"label": "QEBUL", "confidence": 0.26}, {"label": "TEDRIS", "confidence": 0.23}, {"label": "KADRLAR", "confidence": 0.19}],
  "model_version": "9eb8fec"
}
```

- `label` is a code from `taxonomy.yaml`, and `name` is its Azerbaijani name.
- `source` is `classifier` or `llm`, depending on which stage decided.
- `top_k` comes from the classifier for text. For images it holds the LLM's one answer.
- For images, `label` is `null` when the LLM failed; `needs_review` is then true.

`POST /chat` answers a question from the official university documents:

```
request:  {"question": "Yataqxana ayda neçəyədir?"}        1 to 1000 characters
response: {"answer": "... [1]", "found": true,
           "sources": [{"n": 1, "document": "yataqxana.docx", "title": "...", "section": "...", "excerpt": "..."}],
           "model": "gemma4:e4b"}
```

`found` is false when the documents hold no answer; then `answer` is "Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım." and `sources` is empty. The numbers in `[n]` match `sources[].n`. If Ollama is down or `CHAT_DOCS` is not set, the reply is 503 with an Azerbaijani `detail`. An answer without any `[n]` marker still has `found` true, with empty `sources`. If the model does not answer within 8 s (for example while Ollama loads it after another model pushed it out of the GPU), the reply is the best matching passage, starting "Model hazırda məşğuldur...", with that passage as source `[1]`.

The service builds the search index in the background when it starts and caches the embeddings in `index_cache.json` next to the first `CHAT_DOCS` entry (or `CHAT_INDEX_CACHE`). The search takes the 3 closest chunks by bge-m3 similarity; bge-m3 runs on the CPU, so the GPU is left to gemma4:e4b, the same model the router uses.

Set `CHAT_DOCS` to the document folders, separated by `:`, and `CHAT_MODEL` to the Ollama model. An entry can also be the organizers' zip itself (`BDU_Hakaton_2026_chatbot_data.zip`); it is unpacked to a temporary folder on each start. In a folder the service reads `.docx`, `.xlsx`, `.pdf` and `.jsonl`: `bdu_rag_korpus.jsonl` rows (`başlıq`, `mətn`, `mənbələr`) and `bdu_sual_cavab.jsonl` question-answer pairs each become one chunk, and the first link in `mənbələr` is returned as `sources[].url`. The QA pairs are searched like any other chunk; there is no fine-tuning. Rebuild and score the chatbot with `ml/chat/compare_models.py eval_questions.json out.json dev gemma4:e4b <CHAT_DOCS entries>`. The organizers' documents may only be used inside the hackathon, so they stay out of git.

`GET /health` returns `{"status": "ok", "model_version": "...", "llm": "up" | "down"}`.

The backend should call `/classify` with a 30 s timeout. A timeout or an error means the letter needs review.

## Tests

```bash
python -m unittest discover ml/tests
```
