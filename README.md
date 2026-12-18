# chudles-hackathon

Team repo for The Chudles at the BSU hackathon.

| File | For |
|---|---|
| [WORKFLOW.md](WORKFLOW.md) | Everyone: how we work day to day (branches, PRs, bus, Claude habits) |
| [TEAM_SETUP.md](TEAM_SETUP.md) | Everyone, tonight: clone, Tailscale, connect to the team bus |
| [CLAUDE.md](CLAUDE.md) | Read by every Claude session: roles, bus commands, git and code rules |
| [PROMPTING.md](PROMPTING.md) | Everyone: how to prompt Claude Code well, ready prompts per role, and the team slash commands |
| [REVIEWING.md](REVIEWING.md) | Lead: review, merge, take only parts of a PR |
| [tools/lead/integrate.sh](tools/lead/integrate.sh) | Lead: merge every member branch locally and run everything together before merging on GitHub |
| [tools/bus/](tools/bus/) | Team bus: server, client and hooks (Python standard library only) |

Branches: `main` is protected and changes only through reviewed pull requests. Each person works on their own long-lived branch (`asif-habilov`, `asif-hajizada`, `ayhan`, `yunis`) and opens pull requests from it into `main`. The lead merges with a merge commit, so the branches stay.

Run the bus tests with `python3 tools/bus/test_bus.py`.
