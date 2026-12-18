# chudles-hackathon

Team repo for The Chudles at the BSU hackathon.

| File | For |
|---|---|
| [TEAM_SETUP.md](TEAM_SETUP.md) | Everyone, tonight: clone, Tailscale, connect to the team bus |
| [CLAUDE.md](CLAUDE.md) | Read by every Claude session: roles, bus commands, git and code rules |
| [REVIEWING.md](REVIEWING.md) | Lead: review, merge, take only parts of a PR |
| [tools/bus/](tools/bus/) | Team bus: server, client and hooks (Python standard library only) |

Branches: `main` is protected and changes only through reviewed pull requests. Each person has a long-lived branch (`asif-habilov`, `asif-hajizada`, `ayhan`, `yunis`) and cuts short task branches named `<name>/<task>` from `main`.

Run the bus tests with `python3 tools/bus/test_bus.py`.
