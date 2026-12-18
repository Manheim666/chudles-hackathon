---
description: Finish the current task. Runs checks, shows the diff, then commits, pushes, opens or updates the PR and marks the bus task done, asking before each step that leaves the laptop.
argument-hint: "[issue-number]"
disable-model-invocation: true
allowed-tools: "Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(gh issue view *) Bash(gh pr view *) Bash(python3 tools/bus/bus.py *) Bash(python tools/bus/bus.py *)"
---

Finish the task for GitHub issue $ARGUMENTS. Strip a leading `#`. If no number was given, ask me for it.

On Windows use `python` instead of `python3` in every bus command below.

1. Run `python3 tools/bus/bus.py status`. Note my role from `me: <role>` and any locks I hold. If the bus is unreachable, tell me and skip the bus steps.
2. Run the checks that exist for the folders I changed. Do not invent commands. Look for a `test:` target in `Makefile`, pytest under `api/` or `ml/`, `lint` and `test` scripts in `frontend/package.json`, and `tools/bus/test_bus.py`. Run only those. If none exist, say so. If a check fails, stop and show me the error. Do not commit around a failing check.
3. Run `git status` and `git diff --stat`. Show me a short summary: which files changed and why, in one line each. Stop and warn me if you see `.env`, `.chudles-bus.json`, Claude login files, `*.token`, model files, uploads or `node_modules`. Point out any file outside my own folders.
4. Propose one commit message in Conventional Commits form with the folder as scope, for example `feat(api): add upload route`. Do not add any Claude or AI attribution line. Use AskUserQuestion to confirm the message and the exact list of files to stage. Then stage those files by name. Never use `git add -A` or `git add .`.
5. Ask me before pushing. Then run `git push` on my personal branch. Never push to `main`. Never force-push.
6. Check for an open PR with `gh pr view --json number,url,state`. If one is open, the push already updated it; add `Closes #<issue>` to its body if it is missing. If none is open, show me the title and body, ask, then run `gh pr create --base main --head <my branch> --title "#<issue> <short title>"` with a body that fills in `.github/pull_request_template.md` and contains `Closes #<issue>`.
7. Find the bus task: in `python3 tools/bus/bus.py tasks`, the one owned by me, status claimed, title containing the issue tag such as `[M1]`, or `#<issue>` if the issue has no tag. If more than one matches, ask me. Then run `python3 tools/bus/bus.py done <bus id> "PR #<pr number>"`.
8. If the change altered something another role depends on (routes, request or response shapes, status codes, label codes, env vars) and no contract post was made yet, show me a one-line `--kind contract` post and ask before sending it.
9. Unlock every file I locked for this task with `python3 tools/bus/bus.py unlock <path>`.
10. End with three lines: the PR link, the bus task id, and anything left undone.
