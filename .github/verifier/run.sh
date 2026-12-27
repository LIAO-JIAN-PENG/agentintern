#!/usr/bin/env bash
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd) work=$1 out=$2
method=$(awk '/^---$/ && n < 2 { n++; next } /^## Language/ { exit } n == 2' "$kit/../../plugin/agents/verifier.md")
# why: `main` is where the PR left the default branch, so the PR cannot change what the verifier is told
override=refs/heads/main:.agentintern/verifier-environment.md
if git -C "$work/repo" cat-file -e "$override" 2>/dev/null; then
  environment=$'\n\n'$(git -C "$work/repo" show "$override")$'\n\n'
  described_by=$override
else
  environment=$(cat "$kit/environment.md")
  described_by=.github/verifier/environment.md
fi
echo "environment description: $described_by" >&2
prompt=$(cat "$kit/prompt.md")
prompt="${prompt%%'{{environment}}'*}$environment${prompt#*'{{environment}}'}

# Method

$method

(Output in the structured format requested here instead of the verify-report format.)"

cli=${VERIFIER_CLI:-$(command -v claude)}
cd "$work"
inside=/$PWD/**
# why: the variable outranks every other effort setting, so CI and a local exam cannot drift apart
PATH="$kit/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1 CLAUDE_CODE_EFFORT_LEVEL=high \
  $cli -p "$prompt" --model sonnet \
  --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --tools "Bash,Read,Grep,Glob,Write" \
  --allowedTools "Bash" "Read($inside)" "Grep($inside)" "Glob($inside)" "Edit($inside)" \
  --disallowedTools "Bash(curl:*),Bash(wget:*),Bash(git push:*)" \
  --permission-mode dontAsk --max-turns 80 --max-budget-usd 4 \
  --json-schema "$(jq -c . "$kit/opinion.schema.json")" --output-format json < /dev/null |
  jq '(if type == "array" then map(select(.type == "result")) | last else . end)
      | (.structured_output // error("the verifier returned no opinion"))
        + {cost_usd: .total_cost_usd, duration_s: (.duration_ms / 1000 | round)}' > "$out"
if [ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && grep -qF -- "$CLAUDE_CODE_OAUTH_TOKEN" "$out"; then
  rm -f "$out"
  echo "the opinion contains the model token; nothing is posted" >&2
  exit 1
fi
