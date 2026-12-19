---
description: Send a question to the right teammate as a row in the Notion Questions database, after showing the exact row.
argument-hint: "[question]"
allowed-tools: "Bash(gh api user *) Bash(git branch *) Bash(gh issue view *) Bash(gh issue list *) Bash(python3 tools/team/team.py inbox) Bash(python tools/team/team.py inbox)"
---

I want to ask the team this: $ARGUMENTS

1. Run `gh api user --jq .login` and find my role in the table in CLAUDE.md.
2. Pick who should answer, using the ownership table in CLAUDE.md:
   - `backend/` or the database: `ayhan`
   - `frontend/`, Docker, CI: `yunis`
   - `ml/`, `data/`, scope, merges: `asif-habilov`
   - `design/`, `frontend/src/theme.ts`, Azerbaijani text in `frontend/src/locales/az.json`, demo, slides: `asif-hajizada`
   - A shared file (`docs/api-contract.md`, schemas, status codes, label codes, `taxonomy.yaml`, `docker-compose.yml`): `everyone`.
   If it is not clear, ask me who.
3. Pick the kind:
   - `ask`: a question.
   - `contract change`: I am announcing or proposing a change to an interface others use (route, data shape, status code, label code, env var). Address it to every role it affects.
   - `blocker`: I cannot go on until they answer.
   - `FYI`: no answer needed, for example "editing docs/api-contract.md: adding deadline".
4. Rewrite the question as one or two short lines a teammate can answer without context: name the file, route or field, and say what I need. No greetings.
5. If the question is about a GitHub issue, find its link with `gh issue view`.
6. Show me the exact row: Question, From (my role), To, Kind, Status `Open`, GitHub issue (link or empty). Wait for my yes.
7. After my yes, add the row with `python3 tools/team/team.py ask --to <role> --kind "<kind>" [--issue <link>] "<question>"` (Windows: `python`). If `team.py` says Notion is not set up, add the row through the Notion MCP server instead (search Notion for "Chudles: Hackathon HQ", Questions database).
8. If both fail, say so and offer a fallback: a comment on the related GitHub issue that mentions the owner's login (`asif-habilov`: `@Manheim666`, `ayhan`: `@AyhanAghayev`, `yunis`: `@YunisSadig`, `asif-hajizada`: `@hajizadaaa`). Show me the exact `gh issue comment <n> --body "..."` command and run it only after my yes.
9. After sending, do not poll. The answer will show up in Notion or in the updates at the top of a later prompt.
