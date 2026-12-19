# Prompting Claude Code on this project

This page is for everyone on the team, including people new to Claude Code. It shows how to ask Claude for work so you get good code on the first or second try. Read it once before you start. Keep it open during the day.

Two things to know first:

- Claude follows `CLAUDE.md`. It already knows our roles, how we use GitHub issues and Notion, the git rules, and that it must ask you before choosing between options. You do not need to repeat those in every prompt.
- On Windows, type `python` wherever this page says `python3`.

## Five team commands

These live in `.claude/commands/`. Type them in Claude Code like any slash command.

| Command | What it does |
|---|---|
| `/start-task 12` | Reads issue #12, assigns it to you and labels it `status:in-progress`, reads open Notion questions for your role and recent activity, tells you the goal and "done", asks you to choose between options, then proposes a plan. No code yet. |
| `/finish-task 12` | Runs the checks that exist, shows the diff, asks you before commit, push and PR, then moves the issue to `status:review`. |
| `/ask-team <question>` | Picks the right teammate, shows you the exact Notion Questions row, and adds it after your yes. |
| `/sync` | Pulls the latest `main` into your branch and walks you through conflicts one file at a time. |
| `/updates` | Shows recent GitHub activity and open Notion questions for you, and says what matters for your current task. |

A normal task is: `/start-task`, work, `/finish-task`, `/clear`. Run `/sync` after the lead merges something. Run `/updates` when you come back from a break. Claude asks you to approve each `git add`, `git commit`, `git push` and `gh pr create` on purpose: read what it will run, then say yes.

## The prompt template

When you write your own prompt, fill in these five parts. Short answers are fine.

```
Goal: <one sentence: what should exist or work when we are done>
Context: <the issue number and the files or folders involved>
Constraints: <what must not change, which library to use or avoid>
Done when: <a command, test or screen that proves it works>
Ask me about: <decisions you want to make yourself>
```

Filled example:

```
Goal: add an endpoint that returns the documents waiting for human review.
Context: issue #14. Files: backend/app/routes.py, backend/app/schemas.py. The document
statuses are listed in docs/api-contract.md.
Constraints: do not change existing routes or the database models. No new
dependencies.
Done when: pytest backend/tests/test_review_queue.py passes and the curl call
for the review status listed in the contract returns a JSON list.
Ask me about: the sort order, and whether the list is paginated.
```

If you are not sure what you want yet, let Claude ask first:

```
I need a review queue screen for low-confidence documents but I have not
decided the details. Interview me with multiple-choice questions until you
could write the spec. Then show me the spec before writing any code.
```

## Rules that get better results

1. **Be specific.** Name the file, describe the symptom, and say what "fixed" looks like. A vague prompt costs you a round of corrections.
2. **Point to files.** Type `@` and a path, like `@backend/app/routes.py`, to put that file into your prompt. Claude then reads the right file instead of searching.
3. **One task per session.** Run `/clear` when you switch tasks. Old history makes answers worse and uses more of your limit.
4. **Use plan mode for multi-file work.** Press `Shift+Tab` until it shows plan mode, or start a single prompt with `/plan`. Claude then reads and proposes before editing, and you approve the plan.
5. **Give it a check to run.** Ask for a test first, or name a command that must pass. Claude can only know it is done if something can prove it.
6. **Paste the exact error.** Copy the full message and the command that caused it. Do not retell it in your own words.
7. **Say what NOT to change.** "Do not touch the database models" stops Claude from "improving" things you did not ask about.
8. **Pick the model for the job.** Use `/model` to choose Sonnet for routine edits, tests and boilerplate. Switch to Opus only for hard bugs or design. For one hard question, put `ultrathink` in that prompt.
9. **Press `Esc` early.** `Esc` stops Claude in the middle and keeps what it did so far. Watch the first minute and stop it the moment it drifts.
10. **Undo with `/rewind`.** `/rewind`, or `Esc` twice on an empty prompt, rolls the code, the chat, or both back to an earlier prompt. It does not undo files that only a shell command changed, so git is still your safety net.
11. **Read the diff before you commit.** Run `git diff` or let `/finish-task` show it. You are the one who answers for this code.
12. **Make Claude explain code you will present.** If the jury might ask about it, you need to understand it. See the section below.

Words like "think hard" or "be thorough" are ordinary text. They do not make Claude work harder. `ultrathink` and `/effort` do.

## Ready-to-copy prompts by role

Replace the parts in angle brackets.

### Backend (`backend/`)

```
Issue #<n>. Add a FastAPI route <METHOD /path> in backend/app/routes.py that
<does what>. Use the existing schemas in backend/app/schemas.py. Write the pytest
test first in backend/tests/, show it to me, then make it pass. Do not change
other routes.
```

```
Add a document status history: every status change is saved with time and
who changed it. Show me the database model change and the migration before
applying anything. Ask me about the column names.
```

```
Check backend/ against docs/api-contract.md. List every route or field that
differs, as a table. Do not fix anything yet.
```

```
This endpoint is slow: <METHOD /path>. Find why, show me the query it runs,
and propose two fixes with their trade-offs.
```

### Frontend (`frontend/`)

```
Issue #<n>. Build the <screen name> page in frontend/src/pages/. It calls
<METHOD /path> as described in docs/api-contract.md. All visible text comes
from frontend/src/locales/az.json. That file belongs to asif-hajizada: ask her with /ask-team
before adding keys, or ask asif-hajizada for the wording with /ask-team.
Show loading, empty and error states.
```

```
Here is a screenshot of the design: <paste image>. Build this component
with our existing styles. Do not add a UI library. Ask me before changing
shared components.
```

```
The upload form sends the file but the list does not refresh. Here is the
browser console error: <paste>. Find the cause in frontend/src/ and fix only
that.
```

### AI / ML (`ml/`, `data/`)

```
Issue #<n>. Write a script in ml/ that trains a baseline department
classifier on data/<file>. Use the frozen train/test split. Print the metrics we
agreed on for ml/ evaluation. Do not tune on the test set. Ask me which
baseline model to start with.
```

```
Add a confidence score to the classifier output. Documents below a threshold
go to human review. Show me how different thresholds behave on the
validation set, and let me pick the value.
```

```
Write field extraction for <field: sender, date, reference number> from OCR
text. Start with 10 test cases from data/samples/ as pytest tests, then
implement until they pass.
```

```
Review ml/<file>.py for data leakage between train and test. List what you
find with file and line. Do not change code.
```

### Design and UI text (`design/`, `frontend/src/locales/`)

```
Read frontend/src/locales/az.json. List every string that sounds like a
literal translation or uses inconsistent terms for the same thing. Suggest
fixes in a table: key, current, suggested. Do not edit the file.
```

```
Write the Azerbaijani UI text for the <screen> page: title, buttons, empty
state, error messages. Formal but short, as a university office would write.
Give me two versions of each to choose from.
```

```
Write a 3-minute demo script that follows one document from upload to its
department. Use only features that work on the current main branch. Mark
every number with "from ml/ evaluation" or leave it blank.
```

```
Build the slide outline for the jury: problem, solution, live demo, how the
model works, results, team. Five to eight slides. Ask me what to cut.
```

### Integration (Docker, CI)

```
docker-compose.yml is shared, so first add a Notion Questions row
(Kind FYI, To everyone) saying I am editing it and why. Then write it
with services api, frontend, db (PostgreSQL) and
ml. Each service reads its settings from .env; add the names with empty
values to .env.example. Ask me about the ports.
```

```
docker compose up fails. Here is the full output: <paste>. Find which
service fails and why. Fix only that service.
```

```
Add a GitHub Actions workflow in .github/workflows/ that runs the api tests
and the frontend build on every pull request. Keep it under 40 lines.
```

### Chatbot (only after the main system works)

```
Build a search over data/kb/ that returns the 3 most relevant passages for a
question, each with its source file and section. No answer generation yet.
Show me results for 5 test questions I will give you.
```

```
Add answer generation on top of the search. Rules: answer only from the
returned passages, cite the source after each claim, and when the passages
do not contain the answer, reply with a fixed Azerbaijani refusal text.
The text goes in az.json, which asif-hajizada owns: ask her for the
wording with /ask-team.
```

```
Write test questions for the chatbot: some that data/kb/ answers and
some it does not. For each, store the expected source or "refuse". Then run them
and show a table of pass and fail.
```

## When things go wrong

**Claude is stuck in a loop** (same fix again and again):

```
Stop. You have tried this fix twice. Do not edit anything. List three
possible causes, how to test each one quickly, and which to try first.
```

If that does not help, `/clear` and start fresh with what you learned.

**The build or tests are broken:**

```
<paste the full error and the command>. Find the root cause before changing
anything. Tell me which file and line, and why. Then propose the smallest
fix.
```

**Merge conflict after `git pull origin main`:** run `/sync`, or:

```
I have merge conflicts after git pull --no-rebase origin main. Go through the files one
at a time. For each, show me my side and main's side in plain words and ask
which to keep. Do not pick a side yourself.
```

**Docker does not start:**

```
docker compose up fails. Output: <paste>. Check in this order: is Docker
running, is a port already in use, is a variable missing from .env, does
one image fail to build. Tell me what you found before changing files.
```

**Claude changed too much:**

```
You changed files I did not ask about. Show me git diff --stat. Undo every
change outside <file or folder> and keep only <the part I wanted>.
```

You can also use `/rewind` to go back to the prompt before the change.

## Bad prompt, better prompt

| Bad | Better |
|---|---|
| "fix the upload" | "Uploading a PDF over 5 MB returns 500. Here is the error: <paste>. Look at the upload route in backend/app/routes.py. Add a test that reproduces it, then fix it." |
| "make the frontend look nice" | "Apply the colors and spacing from design/<file> to the review queue page. Do not change layout or logic." |
| "add AI to classify documents" | "Issue #<n>. Train a baseline classifier in ml/ on data/<file>. Print the agreed metrics on the test set. Ask me which model to use." |
| "write tests" | "Write pytest tests for the status changes in backend/app/services.py: allowed changes, a forbidden change, and an unknown status." |
| "why doesn't it work" | "<paste the command and full error>. What is the root cause? Do not change files yet." |
| "build the chatbot" | "Build only the search part of the chatbot over data/kb/. Return 3 passages with sources. No answer generation yet." |

## Making Claude explain its code for the jury

The jury may point at any part and ask "how does this work?" or "why did you do it this way?". You must answer, not Claude. Use these:

```
Explain @<file> to me as if I am new to the project. What does each function
do, what goes in and comes out, and why is it built this way and not
another way?
```

```
Pretend you are a hackathon jury member. Ask me 5 hard questions about
<feature>. Wait for my answer to each, then tell me what I got wrong.
```

```
Draw the path of one document through the system, from upload to its
department, as a simple diagram with the file names at each step.
```

```
What are the weak points of <feature>? What would break with 10 times more
documents? Give me honest short answers I can say out loud.
```

Write down anything you could not explain and fix that gap before the demo.

## Making Claude Pro last the whole day

Claude Pro has usage limits that reset over time. These habits help you stay within them:

- Run `/clear` between tasks. A long chat sends its whole history with every message.
- Use Sonnet (`/model`) for routine work. Save Opus for the hard parts.
- Name the files with `@` instead of asking Claude to look around the whole repo.
- Write one clear prompt instead of many small corrections.
- Stop wrong work early with `Esc`.
- Use `/btw` for a quick side question. It does not add to the chat history.
- Use `/compact` with a focus only when you must keep a long thread, for example `/compact keep the upload route changes and the test command`.
- Do not poll GitHub or Notion or use `/loop`. Updates arrive with your next prompt.
- Run `/usage` to see what is using your limit.
- If you run out, keep working by hand and add a Notion Activity log row (Kind `note`) so the team knows.
