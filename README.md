# chudles-hackathon

Team repo for The Chudles at the BSU hackathon: incoming university letters are read, routed to one of 7 departments, and the unsure ones go to the clerk (Kargüzar). A chatbot answers from official university documents.

## Run everything

Needs Python 3.12, Node 22, [Ollama](https://ollama.com) and Tesseract with the `aze` language pack.

```bash
ollama pull gemma4:e4b && ollama pull bge-m3
python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt
python3 -m venv ml/.venv && ml/.venv/bin/pip install -r ml/requirements.txt
(cd frontend && npm ci)
CHAT_DOCS=/path/to/chatbot/documents ./dev.sh
```

`dev.sh` starts the ML service (8001), the API (8000) and the web app (3000) with matching addresses. Change ports with `API_PORT`, `ML_PORT`, `WEB_PORT`. The router model `ml/models/router.joblib` is not in git (it holds the organizers' letters); set `ROUTER_BUNDLE` if it lives elsewhere. Without it, every letter goes to the review queue. Other settings are in `backend/.env.example` and `ml/README.md`.

Accounts on first run: `admin` / `admin`, clerk `umumi` / `umumi123`. Change them in the admin panel. The student form at `/send` and the LMS page at `/lms` need no login.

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
