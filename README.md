# chudles-hackathon

Team repo for The Chudles at the BSU hackathon.

| File | For |
|---|---|
| [WORKFLOW.md](WORKFLOW.md) | Everyone: how we work day to day (branches, issues, Notion, PRs, Claude habits) |
| [TEAM_SETUP.md](TEAM_SETUP.md) | Everyone, tonight: clone, log in to `gh`, join Notion, connect Claude |
| [CLAUDE.md](CLAUDE.md) | Read by every Claude session: roles, how to stay up to date, git and code rules |
| [PROMPTING.md](PROMPTING.md) | Everyone: how to prompt Claude Code well, ready prompts per role, and the team slash commands |
| [REVIEWING.md](REVIEWING.md) | Lead: review, merge, take only parts of a PR |
| [tools/lead/integrate.sh](tools/lead/integrate.sh) | Lead: merge every area branch locally and run everything together before merging on GitHub |
| [tools/team/updates.py](tools/team/updates.py) | Hook: reads GitHub and the Notion Activity log separately before each prompt, shows teammates' new activity and open questions, and flags any GitHub event missing from Notion; `--all` shows both, `--check` lists mismatches, `--fix` copies missing events to Notion |
| Notion HQ page | Questions, decisions, API contract, activity log and team log (link in the team chat) |

Branches: `main` is protected and changes only through reviewed pull requests. There is one long-lived branch per area (`front`, `back`, `ml`, `design`, `infra`); anyone working in that area uses it and opens pull requests from it into `main`. The lead merges with a merge commit, so the branches stay.

Tasks are GitHub issues with an `owner:<role>` label. Questions and decisions live in Notion.

## Sənəd Yönləndir — AI routing of incoming documents

Hackathon project (BDU, "routing incoming documents with AI"). The system reads an incoming
letter, extracts its key fields, suggests the department and executor with a vote-based
confidence, and drafts the dərkənar. A clerk always has the final say: high-confidence
documents are routed automatically, the rest wait in a review queue.

Everything runs locally. Documents never leave the machine; the model is served by Ollama.

```
backend/   FastAPI + SQLAlchemy (SQLite) + Ollama pipeline
frontend/  Next.js (App Router, TypeScript)
```

### Setup (Windows, once)

Needs Python 3.12+ and Node 20+.

```powershell
.\setup.ps1
```

This creates `backend/.venv`, installs the Python packages and runs `npm install` in `frontend/`.

#### The model (Ollama)

1. Install Ollama: https://ollama.com/download (or `winget install Ollama.Ollama`).
2. Pull the model and check its exact tag:
   ```powershell
   ollama pull gemma4:e4b
   ollama list
   ```
3. If the tag differs, set `MODEL_NAME` in `backend/.env` (copy `backend/.env.example`).

Without Ollama the app still works: uploads are accepted, a banner says the AI is offline,
and documents go to the review queue for manual routing. Press "Yenidən AI emalı" on a
document once Ollama is running.

On a laptop without a strong GPU, expect roughly 20–60 s per document (one extraction call,
k=5 vote calls, one dərkənar call). Lower `VOTES_K` in `.env` to speed up testing.

### Run

```powershell
.\dev.ps1
```

Opens the API on http://localhost:8000 (docs at `/docs`) and the app on http://localhost:3000.
Or run them separately:

```powershell
cd backend; .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
cd frontend; npm run dev
```

Reset the database to the fictional sample data: `cd backend; .venv\Scripts\python -m app.seed --reset`

Pipeline test (Ollama replaced by a stub): `cd backend; .venv\Scripts\python -m tests.test_pipeline`

### How the AI part works

1. **Intake** (`app/ai/intake.py`): text from TXT/EML/DOCX/digital PDF; scans and photos go to
   the model as images. If the model can't read images, Tesseract OCR (`aze`) is the fallback.
2. **Extraction + classification** in one call with Ollama's `format` = JSON schema, so the reply
   is always valid JSON and `department` can only be one of the active departments (enum built
   from the database at request time). Temperature 0.1.
3. **Prompt** (`app/ai/prompts.py`) lists each active department with its description from the
   database. Adding a department = writing a description; no retraining.
4. **Confidence**: the same department question is asked k=5 times at temperature 0.7; the share
   of votes for the chosen department is the confidence ("5 səsdən 4"). It is a vote share, not a
   calibrated probability, and the UI says so.
5. **Routing**: confidence ≥ threshold (default 85%, `settings` table) → routed automatically;
   otherwise → review queue.
6. **Evidence** phrases are quoted from the document and highlighted in the preview.
7. **Dərkənar** is drafted by a second call; regenerated when the clerk changes department or
   executor (unless they edited it).
8. **Corrections**: when the clerk changes the department, a `corrections` row stores the AI's
   suggestion, the final choice and the document text — training data for the fine-tune.
9. **Natural-language search** (Ctrl+K) → schema-constrained call → filter object shown as chips.
   Without the model it falls back to plain text search and says so.

If Ollama times out or returns something unusable, the document goes to human review with
the error in its history; nothing crashes.

### Config (`backend/.env`)

| Key | Default | |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | |
| `MODEL_NAME` | `gemma4:e4b` | check with `ollama list` |
| `VOTES_K` | `5` | vote calls per document |
| `AUTO_ROUTE_THRESHOLD` | `85` | initial value; editable via `PUT /settings` |
| `OLLAMA_TIMEOUT` | `240` | seconds per call |
| `DATABASE_URL` | SQLite in `backend/data/` | any SQLAlchemy URL |

### API

`POST /documents` (multipart `file` or `text`, `source`) · `GET /documents?tab=&department=&urgency=&status=&q=` ·
`GET /documents/{id}` · `GET /documents/{id}/file` · `POST /documents/{id}/approve` ·
`POST /documents/bulk-approve` · `POST /documents/{id}/reopen` · `POST /documents/{id}/reprocess` ·
`POST /documents/{id}/derkenar` · `POST /search/parse` · `GET/POST/PATCH /departments` ·
`GET/PUT /settings` · `GET /stats?period=7d|30d` · `GET /health` · `WS /ws`
(events: `document_received`, `processing_step`, `document_routed`, `document_updated`).

### Data

All sample documents are fictional and marked "Nümunə" in the UI; their routing decisions are
labelled `nümunə (seed)` and are not model output. Never put real personal data in the repo.

### Status

Done: milestones 1–3 (skeleton, AI v1 pipeline, human loop), plus WebSocket live updates,
Ctrl+K search and the upload screen.

Next: evaluation script + synthetic data generator (`scripts/`), the "AI sənədi oxuyur" demo
screen, dashboard and admin screens, fine-tuning (Unsloth → GGUF → Ollama).
