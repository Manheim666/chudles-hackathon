# Reviewing and merging (lead)

`main` is protected: no direct pushes, every change comes through a pull request, and a PR needs approval from the code owner (the lead) before it can merge. The lead can merge their own PRs without a second approval.

## The normal case: the whole PR is fine

```bash
gh pr list
gh pr view 12 --web
gh pr checks 12
gh pr review 12 --approve
gh pr merge 12 --merge
```

Use a merge commit, not squash: the member keeps working on the same branch, and a squash would make their next PR show old commits again. Before merging, run `tools/lead/integrate.sh` in `~/Desktop/Chudles/integration` and merge only branches it marks as merged.

## Ask for changes

```bash
gh pr review 12 --request-changes --body "Status change must go through change_status"
```

For a one-line fix, leave a suggestion in the GitHub diff view (the ± button in a line comment). The author clicks "Commit suggestion" and the PR updates.

## Fix it yourself, then merge

Contributors' PRs allow edits by maintainers by default, so the lead can push to their branch:

```bash
gh pr checkout 12
git commit -am "fix(api): use change_status"
git push
gh pr merge 12 --merge
```

## Take only part of a PR

GitHub has no button for this. Do it locally and open a new PR with only the parts you want, then close the original.

Whole files from their branch:

```bash
git switch main && git pull
git switch -c take/12
git fetch origin ayhan/request-assign
git checkout origin/ayhan/request-assign -- api/app/routes.py api/tests/test_assign.py
git commit -m "feat(api): assign endpoint (from #12)"
git push -u origin take/12
gh pr create --fill
gh pr close 12 --comment "Took routes and tests in #13; schema change left out because ..."
```

Only some hunks of a file: replace the `git checkout` line with

```bash
git checkout -p origin/ayhan/request-assign -- api/app/services.py
```

Git shows each hunk and you answer `y` or `n`.

Only some commits:

```bash
git cherry-pick <sha1> <sha2>
```

## Conflicts between two PRs

Merge the one other work depends on first (usually backend contract before frontend). Then ask the second author to bring `main` into their branch and fix the conflict there:

```bash
git switch yunis
git pull origin main
git push
```

`integrate.sh` names the conflicting files, so you can tell them which ones.

## Checklist per PR

- [ ] CI green
- [ ] Bus task number in the title; the task is moved to `done` after merge
- [ ] Contract change announced on the bus and `docs/api-contract.md` updated
- [ ] Runs on a fresh clone, not only on the author's laptop
- [ ] No secrets, `.env`, models, uploads
- [ ] The author can explain the code (ask one question if unsure)
