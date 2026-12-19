# Sənəd Yönləndir: AI document routing for Baku State University

Built by The Chudles at the BSU hackathon (December 2026).

Incoming letters arrive in many forms: PDFs, Word files, scans, handwritten photos, e-mails and student requests from the LMS. The system reads each one and routes it to one of 7 departments. Letters it is unsure about go to a clerk (Kargüzar), who picks the department. A second part is a chatbot that answers student questions from official university documents and cites its sources.

All models run locally through [Ollama](https://ollama.com), so no letter leaves the machine.

## How a letter is routed

```
upload / e-mail / LMS form
        │
        ▼
read the text ── PDF text layer, .docx, OCR (Tesseract aze+eng)
        │
        ▼
TF-IDF + logistic regression ── confidence ≥ 0.5 ──► routed
        │ lower, or no readable text (handwriting)
        ▼
gemma4:e4b, one call (text with 4 similar letters, or the page image)
        │ confidence ≥ 0.99 ──► routed
        ▼
review queue: the clerk chooses the department
```

Field extraction (sender, number, date, subject) and the draft resolution (dərkənar) run after routing, so they never delay the decision. The thresholds were chosen on the training letters, not the test set (`ml/eval/thresholds.py`).

## Measured results

These numbers come from runs on this repo's code. The reports name the commit and the test-set hash.

| What | Result | Source |
|---|---|---|
| Routing, frozen test set (56 digital letters) | 92.9% accuracy, macro-F1 0.703; 93% routed automatically, 94.2% of those right | [router_test_d3a152d.md](docs/metrics/router_test_d3a152d.md) |
| Time until a digital letter is routed (warm) | 0.02 to 0.08 s; scans 4 to 7 s | [scan_path_and_speed_d3a152d.md](docs/metrics/scan_path_and_speed_d3a152d.md) |
| Handwritten scans, held-out test split | right department suggested for 8 of 10 | same file |
| Chatbot, held-out questions | 28 of 32 right, 31 of 32 cite a source, 0.7 s median once the model is loaded | PR #134 (the first run is in [chatbot_test.md](docs/metrics/chatbot_test.md)) |

## Run it

Needs Python 3.12, Node 22, Ollama and Tesseract with the `aze` language pack.

```bash
ollama pull gemma4:e4b && ollama pull bge-m3
python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt
python3 -m venv ml/.venv && ml/.venv/bin/pip install -r ml/requirements.txt
(cd frontend && npm ci)
CHAT_DOCS=/path/to/chatbot/documents ./dev.sh        # Windows: .\dev.ps1
```

`dev.sh` starts the ML service (8001), the API (8000) and the web app (3000) with matching addresses. Change the ports with `API_PORT`, `ML_PORT` and `WEB_PORT`.

The router model `ml/models/router.joblib` is not in git, because it holds the organizers' letters. Set `ROUTER_BUNDLE` if it lives elsewhere. Without it, every letter goes to the review queue. Other settings are in `backend/.env.example` and `ml/README.md`.

Demo accounts on first run: `admin` / `admin`, clerk `umumi` / `umumi123`. The student form at `/send` and the LMS page at `/lms` need no login.

## Repository layout

| Folder | What is in it |
|---|---|
| `backend/` | FastAPI API: intake, reading and OCR, the pipeline, statuses, deadlines, auth, e-mail intake ([tests](backend/tests)) |
| `ml/` | ML service: router (`router.py`), chatbot RAG (`chat/`), evaluation scripts (`eval/`, `train/`) ([README](ml/README.md)) |
| `frontend/` | Next.js app: inbox, review queue, upload, document view, admin, student form, LMS prototype with the chat widget ([README](frontend/README.md)) |
| `data/` | Scripts that build the training cases from the organizers' archives, and the frozen split. The data itself is not in git. |
| `docs/` | Hackathon rules, measured results (`metrics/`) and the team's working notes (`team/`) |
| `tools/` | Team helpers: Notion activity sync and the lead's integration script |
| `taxonomy.yaml` | The 7 department codes with their descriptions |

## For the team

| File | For |
|---|---|
| [CLAUDE.md](CLAUDE.md) | Read by every Claude session: roles, staying up to date, git and code rules |
| [docs/team/WORKFLOW.md](docs/team/WORKFLOW.md) | How we work day to day: branches, issues, Notion, PRs |
| [docs/team/TEAM_SETUP.md](docs/team/TEAM_SETUP.md) | First-time setup: clone, `gh`, Notion, Claude |
| [docs/team/PROMPTING.md](docs/team/PROMPTING.md) | How to prompt Claude Code well, with ready prompts per role |
| [docs/team/REVIEWING.md](docs/team/REVIEWING.md) | Lead: review and merge |

`main` is protected: only the lead merges into it. There is one long-lived branch per area (`front`, `back`, `ml`, `design`, `infra`); work in the matching branch and open a pull request into `main`. Tasks are GitHub issues with an `owner:<role>` label; questions and decisions live in Notion.
