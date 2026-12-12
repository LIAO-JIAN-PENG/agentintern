#!/usr/bin/env bash
# why: 04 has deliberately bad acceptance criteria, to confirm classify rejects it and suggests a rewrite
set -euo pipefail
cd "$(dirname "$0")/.."
agentintern labels sync
for f in docs/seed-issues/*.md; do
  title=$(sed -n '1s/^title: //p' "$f")
  body=$(sed '1,2d' "$f")
  url=$(printf '%s' "$body" | gh issue create --title "$title" --body-file -)
  n="${url##*/}"
  echo "→ #$n $title"
  agentintern classify "$n" --comment --label || true
done
