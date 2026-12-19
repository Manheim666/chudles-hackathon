---
description: Finish the current task. Runs checks, shows the diff, then commits, pushes, opens or updates the PR and moves the issue to review, asking before each step that leaves the laptop.
argument-hint: "[issue-number]"
disable-model-invocation: true
allowed-tools: "Bash(gh api user *) Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(gh issue view *) Bash(gh pr view *)"
---

Finish the task for GitHub issue $ARGUMENTS. Strip a leading `#`. If no number was given, ask me for it.

1. Run `git branch --show-current`. If it is `main`, stop and tell me. My role comes from `gh api user --jq .login` and the table in CLAUDE.md.
2. Run the checks that exist for the folders I changed. Do not invent commands. Look for a `test:` target in `Makefile`, pytest under `backend/` or `ml/`, and `lint` and `test` scripts in `frontend/package.json`. Run only those. If none exist, say so. If a check fails, stop and show me the error. Do not commit around a failing check.
3. Run `git status` and `git diff --stat`. Show me a short summary: which files changed and why, in one line each. Stop and warn me if you see `.env`, Claude login files, `*.token`, model files, uploads or `node_modules`. Point out any file outside my own folders.
4. Propose one commit message in Conventional Commits form with the folder as scope, for example `feat(backend): add upload route`. Do not add any Claude or AI attribution line. Use AskUserQuestion to confirm the message and the exact list of files to stage. Then stage those files by name. Never use `git add -A` or `git add .`.
5. Ask me before pushing. Then run `git push` on the current area branch. Never push to `main`. Never force-push.
6. Check for an open PR with `gh pr view --json number,url,state,body`. If one is open, the push already updated it; add `Closes #<issue>` to its body if it is missing. If none is open, show me the title and body, ask, then run `gh pr create --base main --head <my branch> --title "#<issue> <short title>"` with a body that fills in `.github/pull_request_template.md` and contains `Closes #<issue>`.
7. Ask me, then move the issue to review: `gh issue edit <issue> --remove-label status:in-progress --add-label status:review`.
8. If the change altered something another role depends on (routes, request or response shapes, status codes, label codes, env vars) and nobody has raised it yet, show me a Notion Questions row: Question (one line on what changed), From (my role), To (the affected roles), Kind `contract change`, GitHub issue (the issue link). Add it only after my yes, with `python3 tools/team/team.py ask --to <role> --kind "contract change" --issue <link> "<what changed>"` (or the Notion MCP server if `team.py` is not set up). Remind me to update the Notion API contract page and `docs/api-contract.md`.
9. End with three lines: the PR link, the issue's new status label, and anything left undone.
