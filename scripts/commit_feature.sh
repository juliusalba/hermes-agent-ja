#!/bin/bash
# Hermes Feature Commit — Quick commit + register + push
# Usage: bash commit_feature.sh "feat: description" file1.py file2.py ...
#
# What it does:
# 1. Creates a feature branch (auto-named from commit message)
# 2. Stages the specified files
# 3. Commits with the provided message
# 4. Registers each file with the local changes tracker
# 5. Pushes to your fork
# 6. Returns to main

set -e

COMMIT_MSG="$1"
shift
FILES=("$@")

if [ -z "$COMMIT_MSG" ] || [ ${#FILES[@]} -eq 0 ]; then
    echo "Usage: $0 \"feat: description\" file1.py file2.py ..."
    echo ""
    echo "Examples:"
    echo "  $0 \"feat: add crew workspace\" hermes_cli/crew_workspace.py cli.py"
    echo "  $0 \"fix: telegram crash on voice\" gateway/run.py"
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TRACKER="$PROJECT_ROOT/tools/local_changes_tracker.py"

# Generate branch name from commit message
BRANCH_NAME=$(echo "$COMMIT_MSG" | sed 's/^[a-z]*: //' | sed 's/[^a-zA-Z0-9]/-/g' | sed 's/--*/-/g' | tr '[:upper:]' '[:lower:]' | head -c 50)
BRANCH_NAME="feat/$BRANCH_NAME"

echo "=== Hermes Feature Commit ==="
echo "Branch: $BRANCH_NAME"
echo "Message: $COMMIT_MSG"
echo "Files: ${FILES[*]}"
echo ""

# 1. Create branch
cd "$PROJECT_ROOT"
CURRENT=$(git branch --show-current)
if [ "$CURRENT" = "main" ]; then
    git checkout -b "$BRANCH_NAME"
    echo "✓ Created branch: $BRANCH_NAME"
else
    echo "✓ Already on branch: $CURRENT"
fi

# 2. Verify files exist
for f in "${FILES[@]}"; do
    if [ ! -f "$f" ]; then
        echo "⚠ File not found: $f"
    fi
done

# 3. Stage files
git add "${FILES[@]}"
echo "✓ Staged ${#FILES[@]} files"

# 4. Commit
git commit -m "$COMMIT_MSG"
echo "✓ Committed"

# 5. Register with tracker
for f in "${FILES[@]}"; do
    # Skip if file is new (untracked) — tracker only works with tracked files
    if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
        python3 "$TRACKER" track "$f" "$COMMIT_MSG" 2>/dev/null && \
            echo "✓ Tracked: $f" || \
            echo "⚠ Could not track: $f"
    else
        echo "→ New file (not tracked, will be in git history): $f"
    fi
done

# 6. Push to fork
git push -u origin HEAD 2>/dev/null
echo "✓ Pushed to origin"

# 7. Show summary
echo ""
echo "=== Done ==="
echo "Branch: $(git branch --show-current)"
echo "Last commit:"
git log --oneline -1
echo ""
echo "Next steps:"
echo "  1. Test your changes"
echo "  2. Open a PR at: https://github.com/juliusalba/hermes-agent-ja"
echo "  3. Or stay on this branch for more work"
