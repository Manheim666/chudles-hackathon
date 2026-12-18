---
description: Send a question to the right teammate on the team bus, after showing the exact message.
argument-hint: "[question]"
allowed-tools: "Bash(python3 tools/bus/bus.py *) Bash(python tools/bus/bus.py *)"
---

I want to ask the team this: $ARGUMENTS

On Windows use `python` instead of `python3`.

1. Run `python3 tools/bus/bus.py status` to learn my role from `me: <role>`. Do not open `.chudles-bus.json`.
2. Pick who should answer, using the ownership table in CLAUDE.md:
   - `api/` or the database: `ayhan`
   - `frontend/`, Docker, CI: `yunis`
   - `ml/`, `data/`, scope, merges: `asif-habilov`
   - `design/`, `frontend/src/theme.ts`, Azerbaijani text in `frontend/src/locales/az.json`, demo, slides: `asif-hajizada`
   - A shared file (`docs/api-contract.md`, schemas, status codes, label codes, `taxonomy.yaml`, `docker-compose.yml`): everyone.
   If it is not clear, ask me who.
3. Pick the kind. Use `ask` for a question. Use `contract` when I am announcing or proposing a change to an interface others use (route, data shape, status code, label code, env var); contract posts go to everyone.
4. Rewrite the question as one or two short lines a teammate can answer without context: name the file, route or field, and say what I need. No greetings.
5. Show me the exact command, for example `python3 tools/bus/bus.py post "is Document.deadline nullable? needed for the review queue" --to ayhan --kind ask`, and wait for my yes before running it.
6. After sending, do not poll the bus. The answer will appear at the top of a later prompt.
