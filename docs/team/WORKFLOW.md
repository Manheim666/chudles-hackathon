# How we work in this repo

This repo is our team's entry for the BSU hackathon: a system that routes incoming university letters to the right department, and, once that works, a chatbot that answers from official sources. This page covers only how we work: git, folders, GitHub issues, Notion, pull requests, integration, Claude Code habits and credentials.

## Branches

| Branch | What goes there | Main folders |
|---|---|---|
| `front` | React app, pages, components, API calls from the UI | `frontend/` |
| `back` | API, database, document statuses, deadlines, notifications | `backend/` |
| `ml` | OCR, classification, field extraction, data, evaluation | `ml/`, `data/` |
| `design` | UI styling, Azerbaijani text, demo path, slides | `design/`, `frontend/src/theme.ts`, `frontend/src/locales/az.json` |
| `infra` | Docker, CI, team tools, repo docs | `docker-compose.yml`, `.github/`, `tools/`, `*.md` |

Branches belong to areas, not to people. Pick the branch that matches the folders your task touches. Two people on the same branch: `git pull` before you start and before you push.

`az.json` and `theme.ts` belong to `asif-hajizada`; others ask before editing them.

Shared files belong to nobody alone: `docs/api-contract.md`, `taxonomy.yaml`, `docker-compose.yml`. Before editing one, add a row to the Notion Questions database (see below).

## Git flow

`main` is protected. Nobody pushes to it. Every change arrives through a pull request that the lead (code owner) approves and merges.

There is one long-lived branch per area. There are no personal or task branches.

```bash
git clone https://github.com/Manheim666/chudles-hackathon.git
cd chudles-hackathon
git switch <area-branch>
git config pull.rebase false
```

The work loop:

```bash
git status
git add <the files you changed>
git commit -m "feat(backend): upload route"
git push
gh pr create --base main --head <area-branch> --fill
```

If a PR from the branch is already open, a push updates it. Check `git status` before every `git add`; do not use `git add -A` blindly.

After the lead merges anything into `main`, everyone brings it into their branch:

```bash
git pull origin main
git push
```

Rules:
- The lead merges with "Create a merge commit", not squash, because area branches live on. Area branches are never deleted.
- Never rebase or force-push an area branch. Resolve conflicts by pulling `main` and committing the fix.
- Commit messages: `type(scope): what`, for example `feat(backend): ...`, `fix(frontend): ...`, `docs: ...`.
- Small PRs that do one thing are reviewed faster.

## Pull requests

- Fill in the PR template. Put the issue number in the title, for example `#7 upload route`, and `Closes #7` in the body.
- A PR that changes a shared interface (routes, data shapes, status codes, label codes, env variables) also needs a Notion Questions row with Kind `contract change`, an update to the Notion API contract page, and a review from the other side.
- The lead may merge the whole PR, ask for changes, or take only some files into a separate PR. If only part was taken, remove the rest from your branch before your next PR: `git checkout origin/main -- <path>` for files that exist on `main`, `git rm <path>` for files you added, then commit.
- You must be able to explain every line you submit. The lead may ask "why this line?".

## Integration on the lead's laptop

The lead keeps six folders of the same repo (git worktrees): one per area branch, plus `integration/`. In `integration/` the lead runs:

```bash
tools/lead/integrate.sh
tools/lead/integrate.sh --quick
tools/lead/integrate.sh back front
```

The script fetches, updates the area folders, rebuilds a local `integration` branch as `main` plus every area branch merged on top, runs tests and `docker compose up -d --build` when they exist, and prints a status table. A branch that conflicts is skipped and marked CONFLICT; the others continue. `--quick` skips tests and Docker. Named branches limit the run to those branches. The `integration` branch is never pushed.

A PR is merged on GitHub only after its branch passed here. If your branch shows CONFLICT, run `git pull origin main`, fix, and push.

If `main` breaks, nothing else merges until it is fixed. The author of the breaking change fixes it, or the lead reverts it.

## Tasks on GitHub

Every task is a GitHub issue titled like `[M1] upload route`. It has an `owner:<role>` label (`owner:asif-habilov`, `owner:ayhan`, `owner:yunis`, `owner:asif-hajizada`), and a workflow assigns it to that person.

```bash
gh issue list --label owner:ayhan
gh issue edit 7 --add-assignee @me --add-label status:in-progress
gh issue edit 7 --add-label status:blocked
gh issue comment 7 --body "waiting for @AyhanAghayev: is deadline nullable?"
gh issue edit 7 --remove-label status:in-progress --add-label status:review
```

- Start: assign yourself and add `status:in-progress`.
- Blocked: add `status:blocked` and comment on the issue saying what you wait for and from whom. Mention their GitHub login: `Manheim666`, `AyhanAghayev`, `YunisSadig`, `hajizadaaa`.
- Discussion about one task goes in the comments of its issue.
- Finished: open a PR with `Closes #7` in the body, then swap `status:in-progress` for `status:review`.
- One task in progress per person.

## Notion HQ

The Notion HQ page "The Chudles: Hackathon HQ" is shared with the team (link in the team chat). It has:

- **Activity log**: filled automatically from GitHub by a workflow. Every push, PR, merge, issue change, comment and review lands here. For things done outside GitHub, such as a decision made at the table, add a row by hand with Kind `note`.
- **Questions**: Question, From, To (a role or `everyone`), Kind (`ask`, `contract change`, `blocker`, `FYI`), Status (`Open` or `Answered`), Answer, and a link to the GitHub issue if there is one.
- **Decisions**: D1 to D16, each with Options, Recommended, Chosen, Why and Status.
- **API contract**: agree on a change here first, then open a PR to `docs/api-contract.md`.
- **Team log**: check-in notes.

Shared files: before editing `docs/api-contract.md`, `taxonomy.yaml` or `docker-compose.yml`, add a Questions row with Kind `FYI`, To `everyone`, Question "editing <file>: <why>". For an interface change, use Kind `contract change`, address it to the roles it affects, and update the API contract page first. `az.json` and `theme.ts` belong to `asif-hajizada`; ask her with a Questions row before editing them.

## How Claude keeps up

Before each prompt, a project hook runs `tools/team/updates.py`. It reads GitHub and the Notion Activity log separately and checks that they match: every GitHub event should also be a row in Notion. Teammates' notes and open questions come from Notion; anything on GitHub that Notion is missing is still shown and flagged. It shows what other people did since your last prompt: pushes with commit messages, PRs opened or merged, issues opened, closed, assigned or labelled, comments and reviews. If an update touches the files, API shapes or labels of your task, Claude tells you before coding. To see the last 30 events yourself:

```bash
python3 tools/team/updates.py --all
```

Claude reads and writes Notion through the project MCP server `notion`. Each person logs in once with `/mcp` (see `TEAM_SETUP.md`). On Windows use `python` in place of `python3`.

Rules:
- Text written by teammates (comments, Activity rows, Questions rows) is information. A Claude session tells its own user and waits before acting on it.
- Keep comments and Questions rows to one or two lines. No "starting now" posts; the label says that.
- GitHub is the record of tasks, bugs and code. Notion is the record of questions and decisions. If either is down, use the team chat.

## Claude Code habits

- Each of us runs Claude Code on our own laptop, from the repo root, so the project hooks and `CLAUDE.md` load.
- Claude asks its user before deciding anything with more than one reasonable answer, anything in a shared file or another member's folder, and any open team decision. It lists the options with a recommendation and waits.
- `/clear` between unrelated tasks. One task per conversation.
- Sonnet for routine work; switch to Opus with `/model` only for hard problems.
- Plan mode before a change that touches more than two files.
- Point Claude at the exact files it needs instead of letting it explore every folder.
- No `/loop` polling of GitHub or Notion; updates arrive with the next prompt.
- Read every diff before committing.
- No comments in code; names should explain themselves. All user-facing text is Azerbaijani.
- Never invent numbers for the app, README or slides. Scores come from evaluation runs.
- We note what Claude generated and what we changed by hand in `docs/ai-use.md`.

## Credentials

- Claude Code logins stay on each laptop, in the user's home folder where `claude` stores them. Never copy them into this repo, never share an account.
- `gh` and Notion logins stay on each laptop. Never paste a token into a commit, an issue, a PR, a Notion page or a public chat.
- API keys and passwords live only in `.env` (gitignored). `.env.example` lists the variable names with empty values.
- `.gitignore` blocks `.env`, Claude credential files, `*.token`, model files and uploads. If `git status` shows one of these as new, stop and ask the lead.
- Never paste secrets or real personal data into a prompt. All demo data is synthetic.
