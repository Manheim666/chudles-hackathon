#!/usr/bin/env bash
set -uo pipefail

ALL=(asif-habilov ayhan yunis asif-hajizada)
QUICK=0
PICK=()
for a in "$@"; do
  case "$a" in
    --quick) QUICK=1 ;;
    -h|--help) echo "usage: integrate.sh [--quick] [branch ...]"; exit 0 ;;
    *) PICK+=("$a") ;;
  esac
done
[ ${#PICK[@]} -eq 0 ] && PICK=("${ALL[@]}")

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT"
if [ "$(git branch --show-current)" != "integration" ]; then
  echo "Run this from the integration folder (~/Desktop/Chudles/integration)."; exit 1
fi
if ! git diff --quiet HEAD; then
  echo "integration has uncommitted changes to tracked files. Commit them elsewhere or run git restore . first."; exit 1
fi

git fetch --prune -q origin || { echo "git fetch failed"; exit 1; }

for m in "${ALL[@]}"; do
  dir="$ROOT/../$m"
  [ -d "$dir" ] || continue
  if git -C "$dir" diff --quiet HEAD; then
    git -C "$dir" pull -q --ff-only 2>/dev/null || echo "note: $m folder not fast-forwarded (local commits?)"
  else
    echo "note: $m folder has local edits, not updated"
  fi
done

git switch -q -C integration origin/main
declare -A RESULT
for m in "${PICK[@]}"; do
  if ! git show-ref -q "refs/remotes/origin/$m"; then RESULT[$m]="no branch"; continue; fi
  n=$(git rev-list --count "integration..origin/$m")
  if [ "$n" = "0" ]; then RESULT[$m]="nothing new"; continue; fi
  if out=$(git merge -q --no-ff --no-edit "origin/$m" 2>&1); then
    RESULT[$m]="merged ($n commits)"
  elif git rev-parse -q --verify MERGE_HEAD >/dev/null; then
    files=$(git diff --name-only --diff-filter=U | tr '\n' ' ')
    git merge --abort
    RESULT[$m]="CONFLICT: $files"
  else
    RESULT[$m]="ERROR: $(echo "$out" | tail -1)"
  fi
done

TESTS="skipped"
COMPOSE="skipped"
if [ "$QUICK" = "0" ]; then
  if [ -f Makefile ] && grep -q '^test:' Makefile; then
    if make -s test >/tmp/integrate-test.log 2>&1; then TESTS="pass"; else TESTS="FAIL (see /tmp/integrate-test.log)"; fi
  elif [ -f tools/team/test_team.py ]; then
    if python3 tools/team/test_team.py >/tmp/integrate-test.log 2>&1; then TESTS="pass (team tools only)"; else TESTS="FAIL (see /tmp/integrate-test.log)"; fi
  fi
  if [ -f docker-compose.yml ] || [ -f compose.yaml ]; then
    if docker compose up -d --build >/tmp/integrate-compose.log 2>&1; then COMPOSE="up"; else COMPOSE="FAIL (see /tmp/integrate-compose.log)"; fi
  else
    COMPOSE="no compose file"
  fi
fi

echo
printf '%-15s %s\n' "branch" "result"
printf '%-15s %s\n' "------" "------"
for m in "${PICK[@]}"; do printf '%-15s %s\n' "$m" "${RESULT[$m]}"; done
echo
echo "tests:   $TESTS"
echo "compose: $COMPOSE"
echo
echo "Merge on GitHub only the branches marked merged, and only if tests and compose are fine."
