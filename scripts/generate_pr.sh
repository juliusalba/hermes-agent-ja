#!/bin/bash
# Generate a PR description with before/after visuals from your current branch
# Usage: bash generate_pr.sh
#
# Outputs a markdown PR description to stdout — copy it to your PR

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

BRANCH=$(git branch --show-current)
if [ "$BRANCH" = "main" ]; then
    echo "Error: You're on main. Create a feature branch first."
    exit 1
fi

# Get commits on this branch since it diverged from main
MERGE_BASE=$(git merge-base main HEAD)
COMMITS=$(git log --oneline "$MERGE_BASE..HEAD")
COMMIT_MSG=$(git log --format="%s" -1)
NUM_COMMITS=$(echo "$COMMITS" | wc -l | tr -d ' ')

# Get changed files
CHANGED_FILES=$(git diff --name-only main...HEAD)
NEW_FILES=$(git diff --name-only --diff-filter=A main...HEAD)
MODIFIED_FILES=$(git diff --name-only --diff-filter=M main...HEAD)

# Count changes
STATS=$(git diff --stat main...HEAD | tail -1)

# Generate the PR body
cat << EOF
## What this adds
$COMMIT_MSG

## Changes
$(echo "$CHANGED_FILES" | while read f; do echo "- \`$f\`"; done)

## Stats
$STATS across $NUM_COMMITS commit(s).

## Commits
\`\`\`
$COMMITS
\`\`\`

## Before → After

> Fill in the before/after for each meaningful change:

### Change 1: [Title]

**Before:**
\`\`\`
[what was there before]
\`\`\`

**After:**
\`\`\`
[what you added/changed]
\`\`\`

**Impact:** [what this enables or fixes]

---

### Change 2: [Title]

**Before:**
\`\`\`
[what was there before]
\`\`\`

**After:**
\`\`\`
[what you added/changed]
\`\`\`

**Impact:** [what this enables or fixes]

---

## Testing
- [ ] Tested locally
- [ ] No breaking changes
- [ ] Registered with local_changes_tracker

## Related
Closes #
EOF
