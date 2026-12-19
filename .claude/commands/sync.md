---
description: Bring the latest main into my area branch and resolve conflicts file by file, asking before choosing a side.
disable-model-invocation: true
allowed-tools: "Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(git fetch *)"
---

Bring the latest `main` into my branch.

1. Run `git branch --show-current`. It must be an area branch (`front`, `back`, `ml`, `design`, `infra`), not `main`. If not, stop and tell me.
2. Run `git status`. If there are uncommitted changes, stop and ask me whether to commit them first (with `/finish-task` or a plain commit). Do not use `git stash`; on the lead's laptop several folders share one stash list.
3. Run `git pull --no-rebase origin main`. Never rebase and never force-push.
4. If it merged cleanly, show me the list of new commits from `git log --oneline -10` and ask before running `git push`.
5. If there are conflicts, list the files from `git diff --name-only --diff-filter=U`. Then go through them one at a time:
   - Show both sides in plain words: what my branch has, what `main` has, and who probably wrote the `main` side (from the folder owner in CLAUDE.md).
   - Use AskUserQuestion with the options: keep mine, keep main's, combine both (show the combined version), or stop and ask the owner in a comment on the GitHub issue. Put your recommendation first, marked "(Recommended)".
   - Edit the file only after I answer. Make sure no `<<<<<<<`, `=======` or `>>>>>>>` lines remain.
   - If the file belongs to another role or is a shared file, recommend asking its owner.
6. When all files are resolved, run the checks that exist for the changed folders (see `/finish-task` step 2), then `git add` the resolved files by name and `git commit --no-edit`.
7. Ask before `git push`.
8. If I want to give up halfway, `git merge --abort` returns the branch to where it was. Ask before running it.
