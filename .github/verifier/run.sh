#!/usr/bin/env bash
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd) work=$1 out=$2
method=$(awk '/^---$/ && n < 2 { n++; next } /^## Language/ { exit } n == 2' "$kit/../../plugin/agents/verifier.md")
prompt="$(cat "$kit/prompt.md")

# Method

$method

(Output in the structured format requested here instead of the verify-report format.)"

cli=${VERIFIER_CLI:-$(command -v claude)}
cd "$work"
inside=/$PWD/**
PATH="$kit/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1 \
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
