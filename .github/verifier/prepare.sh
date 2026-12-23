#!/usr/bin/env bash
set -euo pipefail
repo=$1 pr=$2 out=$3
mkdir -p "$out/scratch"

gh api "repos/$repo/pulls/$pr" > "$out/pr.tmp"
branch=$(jq -r .head.ref "$out/pr.tmp")
issue=${branch#agent/}
issue=${issue%%-*}
[[ $branch == agent/* && $issue =~ ^[0-9]+$ ]] || { echo "not an agent branch: $branch" >&2; exit 1; }

gh api "repos/$repo/issues/$issue" | jq -r '"# Issue #\(.number): \(.title)\n\n\(.body // "")"' > "$out/issue.md"
jq -r '.body // ""' "$out/pr.tmp" > "$out/implementer-report.md"
rm "$out/pr.tmp"

newest() {
  for page in 1 2 3; do gh api "repos/$repo/$1&sort=created&direction=desc&per_page=100&page=$page"; done | jq -s 'add'
}
newest "issues?state=all" > "$out/issues.tmp"
newest "issues/comments?" > "$out/comments.tmp"
jq -n --slurpfile issues "$out/issues.tmp" --slurpfile comments "$out/comments.tmp" '
  def trusted:
    if .user.type == "Bot" then .user.login | IN("github-actions[bot]", "claude[bot]")
    else .user.type == "User" and (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")) end;
  ($comments[0] | map(select(trusted)) | group_by(.issue_url) | map({key: (.[0].issue_url | split("/") | last), value: map({author: .user.login, created_at, body})}) | from_entries) as $by
  | $issues[0] | sort_by(.number) | map(
      ($by[.number | tostring] // []) as $kept
      | select(trusted or $kept != [])
      | (if trusted then {title, body, author: .user.login} else {title: "", body: null, author: null} end) as $text
      | {number, title: $text.title, body: $text.body, state, created_at, author: $text.author, is_pr: has("pull_request"), comments: $kept})
' > "$out/alm-snapshot.json"
rm "$out/issues.tmp" "$out/comments.tmp"
