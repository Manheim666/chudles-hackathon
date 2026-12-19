# Team setup (do this tonight, 15 minutes each)

We coordinate through GitHub only: issues for tasks, questions and decisions, PRs for code, comments for talk. These four steps connect your laptop and your Claude session to it.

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

Pick GitHub.com, HTTPS, and log in with the browser. Claude uses `gh` to read issues, change labels, open PRs and show you what teammates did (`/updates`).

## 3. Start Claude

```bash
claude
```

Run it from the repo folder. It reads `CLAUDE.md` and the team commands in `.claude/commands/`.

## 4. Check that it works

```bash
gh issue list --limit 5
```

This prints the latest issues. If it prints an error, go back to step 2. Then type `/updates` inside Claude: it should summarise recent pushes, PRs and issues.

## Windows notes

- Use Git Bash for the commands on this page.
- Type `python` wherever this page says `python3` (not `py`).
- Install the GitHub CLI from cli.github.com if `gh` is not found.

## How a normal hour looks

```mermaid
sequenceDiagram
    participant A as Backend session
    participant GH as GitHub
    participant F as Frontend session
    participant L as Lead
    A->>GH: assign #4, label status:in-progress
    A->>GH: comment on #4: contract change, Request.deadline added
    GH-->>F: /updates shows the comment
    F->>GH: comment on #4 to ayhan: is deadline nullable?
    A->>GH: reply: yes
    A->>GH: PR #12, Closes #4, label status:review
    L->>GH: review, merge or take parts
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `gh` says you are not logged in | Run `gh auth login` again. |
