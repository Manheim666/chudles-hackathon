# ML service

Routes a letter's text to one of the departments in `taxonomy.yaml`.

1. TF-IDF + logistic regression decides when its confidence is at least 0.7.
2. Otherwise gemma4:e4b (Ollama) decides. It sees the 4 most similar labelled training letters as examples.
3. gemma4 also answers once without examples. If the two answers differ, or Ollama fails, `needs_review` is true and the letter goes to the clerk (Karguzar).

Results on the frozen test set are in `docs/metrics/`.

## Run

```bash
pip install -r ml/requirements.txt
ollama pull gemma4:e4b
ollama pull bge-m3
CHAT_DOCS=../organizer_data/chatbot/BDU_Hakaton_2026_chatbot_data:../organizer_data/ders_keyfiyyeti \
  uvicorn --app-dir ml service:app --port 8001
```

The service loads `ml/models/router.joblib` (or the path in `ROUTER_BUNDLE`). The file is not in git, because it holds the text of the organizer training letters (they are the LLM's examples). Do not share it outside the team. Build it on the lead's laptop with `ml/eval/score_test.py` and copy it over.

## Contract (C2)

`POST /classify` with body `{"text": "..."}`. The text must be 1 to 200 000 characters; anything else returns 422.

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
- `top_k` always comes from the classifier.

`POST /chat` answers a question from the official university documents:

```
request:  {"question": "Yataqxana ayda neçəyədir?"}        1 to 1000 characters
response: {"answer": "... [1]", "found": true,
           "sources": [{"n": 1, "document": "yataqxana.docx", "title": "...", "section": "...", "excerpt": "..."}],
           "model": "gemma4:e4b"}
```

`found` is false when the documents hold no answer; then `answer` is "Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım." and `sources` is empty. The numbers in `[n]` match `sources[].n`. If Ollama is down or `CHAT_DOCS` is not set, the reply is 503 with an Azerbaijani `detail`. The service builds the search index in the background when it starts (about 20 s); answers then take a few seconds. An answer without any `[n]` marker still has `found` true, with empty `sources`.

Set `CHAT_DOCS` to the document folders, separated by `:`, and `CHAT_MODEL` to the Ollama model. The organizers' documents may only be used inside the hackathon, so they stay out of git.

`GET /health` returns `{"status": "ok", "model_version": "...", "llm": "up" | "down"}`.

The backend should call `/classify` with a 30 s timeout. A timeout or an error means the letter needs review.

## Tests

```bash
python -m unittest discover ml/tests
```
