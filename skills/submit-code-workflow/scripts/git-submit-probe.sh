#!/usr/bin/env bash
set -euo pipefail

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "not_git_repo=true"
  exit 0
fi

repo_root="$(git rev-parse --show-toplevel)"
branch="$(git branch --show-current 2>/dev/null || true)"
upstream="$(git rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null || true)"
latest_tag="$(git describe --tags --abbrev=0 2>/dev/null || true)"
origin_url="$(git remote get-url origin 2>/dev/null || true)"
origin_url="$(printf '%s' "$origin_url" | sed -E 's#^([[:alnum:]+.-]+://)[^/@]+@#\1#')"
package_version=""

if [[ -f "$repo_root/package.json" ]]; then
  package_version="$(
    node -e "const fs=require('fs'); const p=JSON.parse(fs.readFileSync(process.argv[1], 'utf8')); console.log(p.version || '')" "$repo_root/package.json" 2>/dev/null || true
  )"
fi

ahead="unknown"
behind="unknown"
if [[ -n "$upstream" ]]; then
  read -r behind ahead < <(git rev-list --left-right --count "$upstream"...HEAD 2>/dev/null || echo "unknown unknown")
fi

commits_since_tag=""
commit_subjects=""
commit_messages_for_detection=""
if [[ -n "$latest_tag" ]]; then
  commits_since_tag="$(git log --format='%h %s' "$latest_tag"..HEAD 2>/dev/null || true)"
  commit_subjects="$(git log --format='%s' "$latest_tag"..HEAD 2>/dev/null || true)"
  commit_messages_for_detection="$(git log --format='%s%n%b' "$latest_tag"..HEAD 2>/dev/null || true)"
else
  commits_since_tag="$(git log --format='%h %s' -n 20 2>/dev/null || true)"
  commit_subjects="$(git log --format='%s' -n 20 2>/dev/null || true)"
  commit_messages_for_detection="$(git log --format='%s%n%b' -n 20 2>/dev/null || true)"
fi

recommendation="no-tag"
if [[ -n "$commits_since_tag" ]]; then
  if printf '%s\n' "$commit_messages_for_detection" | grep -Eiq 'BREAKING CHANGE|^[a-z]+(\(.+\))?!:'; then
    recommendation="major"
  elif printf '%s\n' "$commit_subjects" | grep -Eiq '^feat(\(.+\))?:'; then
    recommendation="minor"
  elif printf '%s\n' "$commit_subjects" | awk '
    NF && $0 !~ /^(fix|perf|chore|docs|refactor|test|style|build|ci)(\(.+\))?:/ { bad=1 }
    END { exit bad ? 1 : 0 }
  '; then
    recommendation="patch"
  else
    recommendation="review"
  fi
fi

next_patch=""
next_minor=""
next_major=""
if [[ "$latest_tag" =~ ^v?([0-9]+)\.([0-9]+)\.([0-9]+)$ ]]; then
  major="${BASH_REMATCH[1]}"
  minor="${BASH_REMATCH[2]}"
  patch="${BASH_REMATCH[3]}"
  next_patch="v${major}.${minor}.$((patch + 1))"
  next_minor="v${major}.$((minor + 1)).0"
  next_major="v$((major + 1)).0.0"
fi

echo "repo_root=$repo_root"
echo "branch=$branch"
echo "upstream=$upstream"
echo "origin_url=$origin_url"
echo "ahead=$ahead"
echo "behind=$behind"
echo "latest_tag=$latest_tag"
echo "package_version=$package_version"
echo "tag_recommendation=$recommendation"
echo "next_patch=$next_patch"
echo "next_minor=$next_minor"
echo "next_major=$next_major"
echo
echo "status_sb:"
git status -sb
echo
echo "staged_files:"
git diff --name-status --cached
echo
echo "unstaged_files:"
git diff --name-status
echo
echo "untracked_files:"
git ls-files --others --exclude-standard
echo
echo "commits_since_latest_tag:"
printf '%s\n' "$commits_since_tag"
