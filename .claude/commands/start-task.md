---
description: Start work on a GitHub issue. Reads the issue, claims it on the team bus, agrees on done and a plan before any code.
argument-hint: "[issue-number]"
allowed-tools: "Bash(gh issue view *) Bash(python3 tools/bus/bus.py *) Bash(python tools/bus/bus.py *) Bash(git status *) Bash(git branch *)"
---

Start work on GitHub issue $ARGUMENTS. Strip a leading `#` if there is one. Do not write or edit code until step 6 is done.

On Windows use `python` instead of `python3` in every bus command below.

1. Find out who I am: run `python3 tools/bus/bus.py status`. The first line reads `me: <role>`. Do not open `.chudles-bus.json`; it holds the bus token. If the bus is unreachable, tell me, skip the bus steps and go on. We will use the team chat.
2. Check the branch with `git branch --show-current`. It should be my role name. If it is `main` or another person's branch, stop and tell me.
3. Read the issue: `gh issue view <number> --json number,title,body,labels,assignees`. Its title starts with a tag like `[M1]`. If it has no tag, use `#<issue number>` as the tag. Remember three different things: the issue number, the tag, and later the bus task id. They are not the same number.
4. Run `python3 tools/bus/bus.py tasks` and look for a task whose title contains the tag.
   - Found, unowned or mine: claim it with `python3 tools/bus/bus.py claim <bus id>`.
   - Not found: add it with `python3 tools/bus/bus.py add "[tag] issue title" --owner <my role>`, read the id from `task #N added`, then claim N.
   - Owned by someone else: stop. Tell me who has it and offer to run `/ask-team`.
   - If it lists `needs #...` and that task is not done, tell me before going on.
5. Tell me in plain words, in five lines or fewer: the goal, which folders it touches, and what "done" means. Take "done" from the issue if it says so. If the task touches a folder another role owns (see the table in CLAUDE.md) or a shared file, say so.
6. Ask me before you plan. Use AskUserQuestion:
   - Confirm what "done" means, unless the issue already says it clearly.
   - For every real choice (library, approach, data format, file layout, UI pattern, scope), give 2 to 4 options with your recommendation first, marked "(Recommended)". For each one say what it means, the good, the bad, and how long it takes. Explain technical words briefly.
7. After my answers, propose a short plan: the files you will change, the order, and the command that proves it works (a test, a curl call, or a page to open). If the plan touches more than two files, suggest plan mode. If it changes a shared file, list the `lock` command you would run and wait for my yes.
