# Team setup (do this tonight, 15 minutes each)

## 1. Everyone: GitHub and the repo

1. Accept the invite to `Manheim666/chudles-hackathon` (email or github.com/notifications).
2. Clone and switch to your branch:

```bash
git clone https://github.com/Manheim666/chudles-hackathon.git
cd chudles-hackathon
git switch YOUR_BRANCH    # ayhan, yunis or asif-hajizada
```

You work on this branch all event. Push often; open a pull request from it into `main` when a piece works. After the lead merges, run `git pull origin main`. Your Claude login stays on your laptop: never copy anything from `~/.claude` into the repo.

The lead does not clone: their folders are already set up in `~/Desktop/Chudles/`, and they work in `asif-habilov/`.

## 2. Everyone: Tailscale

The team bus runs on the lead's laptop. Tailscale puts the four laptops on one private network, so it works tonight from different homes and tomorrow even if the venue Wi-Fi blocks laptop-to-laptop traffic.

1. Install from tailscale.com/download and sign in (a Google or GitHub account is fine).
2. The lead sends you an invite link to the tailnet. Accept it.
3. Check: `tailscale ping <lead-laptop-name>` answers.

If Tailscale is down tomorrow, use the lead's LAN address instead (`ip addr` / `ipconfig` on the lead's laptop) in step 4. Only the URL changes.

## 3. Lead only: start the bus

```bash
cd ~/Desktop/Chudles/asif-habilov
export CHUDLES_BUS_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(18))')"
echo "$CHUDLES_BUS_TOKEN"
python3 tools/bus/server.py
```

Send the token to the team in a private chat, never in the repo or a group other teams can read. The server listens on port 8765 and keeps data in `~/.chudles-bus.sqlite3`, so a restart loses nothing. Restart it after merging changes under `tools/bus/`. Find the address with `tailscale ip -4`.

## 4. Everyone: connect your Claude session

```bash
python3 tools/bus/bus.py setup --url http://LEAD_TAILSCALE_IP:8765 --token TOKEN --role ayhan
python3 tools/bus/bus.py post "connected"
```

Windows: use `python` (not `py`) instead of `python3`, and run multi-command lines in Git Bash; setup also records your Python path for the hooks.

Then start `claude` in the repo folder. Claude Code asks once to trust the project hooks in `.claude/settings.json`; accept. From then on each prompt starts with any new bus messages, and edits to files a teammate locked are blocked.

Test it: ask Claude "what is on the team bus?" It should run `bus.py tasks` and `bus.py read`.

## 5. Browser board (fallback)

If someone's Claude Code is not working, they can still follow the team from a browser. Open `http://LEAD_TAILSCALE_IP:8765/` in a browser, pick your name, paste the token. The board shows messages, tasks and locks and refreshes every 3 seconds. You can post, add tasks, claim and finish them.

## How a normal hour looks

```mermaid
sequenceDiagram
    participant A as Backend session
    participant Bus as Team bus
    participant F as Frontend session
    participant L as Lead
    A->>Bus: claim #4, lock schemas.py
    A->>Bus: contract: Request.deadline added
    Bus-->>F: shown at next prompt
    F->>Bus: ask ayhan: is deadline nullable?
    Bus-->>A: shown at next prompt
    A->>Bus: answer: yes
    A->>L: PR #12 (#4)
    L->>L: review, merge or take parts
    A->>Bus: done #4, unlock
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `[team bus unreachable]` at the top of prompts | Lead's server stopped or laptop asleep. Restart it; check `tailscale status`. Work continues without the bus. |
| `bus error 401` | Wrong token. Run setup again. |
| Edit blocked "locked on the team bus" | Ask the owner on the bus. Locks clear with `bus.py unlock PATH`; the lead can use `--force` for a stale lock. |
| Hook not firing | Run `claude` from the repo root and accept the project hooks; check `/hooks`. |
