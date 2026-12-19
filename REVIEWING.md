# Reviewing and merging (lead)

`main` is protected: no direct pushes, every change comes through a pull request, and a PR needs the code owner's approval (the lead) before it can merge. GitHub never lets anyone approve their own PR, so the lead merges their own PRs with the admin flag.

The lead's laptop has one folder per branch in `~/Desktop/Chudles/` (git worktrees). A branch can be open in only one folder at a time, so each command below says where to run it.

## 1. Test everything together first

```bash
cd ~/Desktop/Chudles/integration
tools/lead/integrate.sh            # add --quick to skip tests and Docker
```

It merges `main` plus every member branch into the local `integration` branch and prints `merged`, `nothing new` or `CONFLICT: <files>` per branch, then the test and Docker results. Merge on GitHub only branches marked `merged`, and only when tests and Docker are fine.

## 2. The whole PR is fine

A teammate's PR:

```bash
gh pr list
gh pr view 12 --web
gh pr review 12 --approve
gh pr merge 12 --merge
```

Your own PR:

```bash
gh pr merge 12 --merge --admin
```

Always "merge commit", never squash: the member keeps working on the same branch, and a squash would make their next PR show old commits again. Branches are not deleted on merge.

## 3. Ask for changes

```bash
gh pr review 12 --request-changes --body "Status changes must go through change_status"
```

For a one-line fix, leave a suggestion in the GitHub diff view (the ± button in a line comment). The author clicks "Commit suggestion" and the PR updates.

## 4. Fix it yourself, then merge

The member's branch is already open in its own folder, so work there:

```bash
cd ~/Desktop/Chudles/ayhan
git pull
git commit -am "fix(api): use change_status"
git push
gh pr merge 12 --merge
```

Tell the member in a comment on the PR (mention their GitHub login) so they run `git pull` before their next commit.

## 5. Take only part of a PR

GitHub has no button for this. Copy the parts you want onto your own branch, open a PR with them, and close the original.

```bash
cd ~/Desktop/Chudles/asif-habilov
git pull origin main
git fetch origin ayhan
git checkout origin/ayhan -- api/app/routes.py api/tests/test_routes.py
git commit -m "feat(api): document routes (from #12)"
git push
gh pr create --base main --head asif-habilov --fill
gh pr close 12 --comment "Took routes and tests in the new PR; left the schema change out because ..."
```

Only some changes inside a file: replace the `git checkout` line with `git checkout -p origin/ayhan -- api/app/services.py` and answer `y` or `n` for each change.

Only some commits: `git cherry-pick <sha1> <sha2>`.

Then the member brings `main` into their branch (`git pull origin main`) and deletes what you did not take, or keeps it for a later PR.

## 6. Conflicts between two branches

Merge first the branch the other one depends on (usually the backend contract before the frontend). Then the second member, on their own laptop, brings `main` into their branch and fixes the conflict there:

```bash
git pull --no-rebase origin main
git push
```

`integrate.sh` names the conflicting files, so you can tell them which ones.

## Checklist per PR

- [ ] `integrate.sh` shows the branch as `merged`; tests and Docker fine
- [ ] CI green (once `.github/workflows/` exists)
- [ ] Issue number in the title, `Closes #N` in the body, issue labelled `status:review`
- [ ] Contract change has a Notion Questions row (Kind `contract change`), the Notion API contract page and `docs/api-contract.md` are updated
- [ ] No secrets, `.env`, Claude login files, models, uploads
- [ ] The author can explain the code (ask one question if unsure)

## Keep GitHub and Notion matching

Every GitHub event should also be a row in the Notion Activity log. If a teammate reports a `MISMATCH` line, or once an hour:

```bash
python3 tools/team/updates.py --check
python3 tools/team/updates.py --fix
```

`--check` lists GitHub events of the last hour that Notion is missing. `--fix` copies them in. If many are missing, open the Actions tab: the "Log activity to Notion" run is probably failing, most often because the `NOTION_TOKEN` secret is missing or the integration lost access to the HQ page.
