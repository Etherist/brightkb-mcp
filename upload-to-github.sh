#!/usr/bin/env bash
set -Eeuo pipefail

# BrightKB MCP GitHub upload script
# Stages, reviews, commits and pushes changes to origin/main.

export GIT_PAGER=cat
export PAGER=cat

EXPECTED_BRANCH="main"
REMOTE="origin"
COMMIT_MESSAGE="Complete BrightKB MCP v0.1.0 release preparation"

echo "======================================"
echo " BrightKB MCP — GitHub Upload"
echo "======================================"

# Verify repository
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "ERROR: Not inside a Git repository."
    exit 1
fi

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

echo
echo "Repository: $ROOT"

# Verify branch
BRANCH="$(git branch --show-current)"

if [[ "$BRANCH" != "$EXPECTED_BRANCH" ]]; then
    echo "ERROR: Expected branch '$EXPECTED_BRANCH'; found '$BRANCH'."
    exit 1
fi

# Verify remote
if ! git remote get-url "$REMOTE" >/dev/null 2>&1; then
    echo "ERROR: Remote '$REMOTE' is not configured."
    exit 1
fi

echo "Remote: $(git remote get-url "$REMOTE")"
echo "Branch: $BRANCH"

# Check for unresolved merge conflicts
if [[ -n "$(git diff --name-only --diff-filter=U)" ]]; then
    echo "ERROR: Unresolved merge conflicts detected."
    exit 1
fi

# Fetch latest remote state
echo
echo "Fetching latest GitHub state..."

git fetch "$REMOTE"

if ! git show-ref --verify --quiet "refs/remotes/$REMOTE/$EXPECTED_BRANCH"; then
    echo "ERROR: Remote branch $REMOTE/$EXPECTED_BRANCH does not exist."
    exit 1
fi

# Ensure local HEAD contains the remote branch
if ! git merge-base --is-ancestor \
    "$REMOTE/$EXPECTED_BRANCH" HEAD; then
    echo "ERROR: Local branch is behind or has diverged from GitHub."
    echo "Reconcile branches manually before uploading."
    exit 1
fi

# Check whitespace errors
echo
echo "Checking existing changes..."

git diff --check

# Stage repository changes
echo
echo "Staging repository changes..."

git add -A

if git diff --cached --quiet; then
    echo "No changes to upload."
    exit 0
fi

# Review staged files
echo
echo "======================================"
echo " Files staged for upload"
echo "======================================"

git status --short

# Display concise change summary
echo
echo "======================================"
echo " Change summary"
echo "======================================"

git --no-pager diff --cached --stat

# Display changed filenames and change types
echo
echo "======================================"
echo " Staged file list"
echo "======================================"

git --no-pager diff --cached --name-status

# Check staged whitespace errors
git diff --cached --check

# Confirm upload
echo
echo "======================================"
echo " Upload confirmation"
echo "======================================"

read -r -p "Commit and push these changes to GitHub? [y/N] " CONFIRM

if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Upload cancelled. Changes remain staged locally."
    exit 0
fi

# Commit
echo
echo "Creating commit..."

git commit -m "$COMMIT_MESSAGE"

# Verify remote has not advanced since fetch
echo
echo "Checking GitHub branch again..."

git fetch "$REMOTE"

if ! git merge-base --is-ancestor \
    "$REMOTE/$EXPECTED_BRANCH" HEAD; then
    echo "ERROR: GitHub branch advanced or diverged."
    echo "Local commit retained. Push not attempted."
    exit 1
fi

# Push
echo
echo "Pushing to GitHub..."

git push "$REMOTE" "$EXPECTED_BRANCH"

echo
echo "======================================"
echo " Upload completed"
echo "======================================"

echo "Latest commit:"
git log -1 --oneline

echo
echo "Working tree status:"
git status --short

echo
echo "GitHub upload successful."
