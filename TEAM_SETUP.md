# Team setup (do this tonight, 15 minutes each)

We coordinate through two places only: GitHub (tasks, code, comments) and the Notion HQ page (questions, decisions, activity log). These five steps connect your laptop and your Claude session to both.

## 1. GitHub and the repo

1. Accept the invite to `Manheim666/chudles-hackathon` (email or github.com/notifications).
2. Clone and switch to your branch:

```bash
git clone https://github.com/Manheim666/chudles-hackathon.git
cd chudles-hackathon
git switch AREA_BRANCH
git config pull.rebase false
```

`AREA_BRANCH` is `front`, `back`, `ml`, `design` or `infra`: the one that matches the folders your task touches (table in WORKFLOW.md). Switch when your next task is in another area. Push often, and open a pull request into `main` when a piece works. After the lead merges, run `git pull origin main`. Your Claude login stays on your laptop: never copy anything from `~/.claude` into the repo.

The lead does not clone. Their folders are already set up in `~/Desktop/Chudles/`, and they work in `~/Desktop/Chudles/ml`.

## 2. Log in to the GitHub CLI

```bash
gh auth login
```

Pick GitHub.com, HTTPS, and log in with the browser. Claude uses `gh` to read issues, change labels and open PRs, and the update hook uses it to show you what teammates did.

## 3. Accept the Notion invite

Open the Notion invite to the workspace "The Chudles" and accept it. The HQ page "The Chudles: Hackathon HQ" is inside. You need a Notion account. Once you are in, you can see the Activity log, Questions, Decisions, the API contract page and the Team log.

## 4. Start Claude and connect Notion

```bash
claude
```

Run it from the repo folder. Claude Code asks once:

- to trust the project hooks in `.claude/settings.json`: accept. This is how the Notion Activity log reaches Claude before each prompt.
- to use the project MCP server `notion` from `.mcp.json`: approve it.

Then type `/mcp` inside Claude, pick `notion`, and log in to Notion in the browser. Pick the workspace "The Chudles". You do this once.

Last, connect the team helper that lets your Claude log notes and questions to Notion. Asif Habilov sends you one line in a private message (never paste it in the repo or the group chat):

```bash
python3 tools/team/team.py setup --token <token> --activity <id> --questions <id>
```

It saves the token in `.team-notion.json`, which git ignores. It should print "Notion connected" and your role.

## 5. Check that it works

```bash
python3 tools/team/updates.py --all
```

This prints the last 30 events on GitHub (pushes, PRs, issues, comments). If it prints an error about `gh`, go back to step 2.

Then run `python3 tools/team/team.py inbox` and ask Claude: "list open questions for me in Notion". It should read the Questions database and show rows addressed to your role, or say there are none.

## Windows notes

- Use Git Bash for the commands on this page.
- Type `python` wherever this page says `python3` (not `py`).
- Install the GitHub CLI from cli.github.com if `gh` is not found.

## How a normal hour looks

```mermaid
sequenceDiagram
    participant A as Backend session
    participant GH as GitHub
    participant N as Notion
    participant F as Frontend session
    participant L as Lead
    A->>GH: assign #4, label status:in-progress
    A->>N: Questions row: contract change, Request.deadline added
    GH-->>N: Activity log row (automatic)
    GH-->>F: update shown at next prompt
    F->>N: Questions row to ayhan: is deadline nullable?
    A->>N: Answer: yes
    A->>GH: PR #12, Closes #4, label status:review
    L->>GH: review, merge or take parts
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `updates.py` says `gh` is not logged in | Run `gh auth login` again. |
| `updates.py --all` says "Notion not set up on this laptop" | Run the `team.py setup` line from Asif Habilov. Then `--all` shows a "From Notion" and a "From GitHub" part. |
| A `MISMATCH` line in the updates | Tell Asif Habilov. GitHub events are not reaching Notion; he checks the Actions tab and runs `python3 tools/team/updates.py --fix`. |
| No updates at the top of prompts | Run `claude` from the repo root and accept the project hooks; check `/hooks`. |
| Claude cannot reach Notion | Run `/mcp`, pick `notion`, log in again. Make sure you accepted the Notion page invite. |
| Notion is down | Comment on the GitHub issue and mention the person's login instead. |
