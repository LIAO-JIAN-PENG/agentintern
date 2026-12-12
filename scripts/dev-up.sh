#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv 2>/dev/null || true
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -e ".[dev]"
agentintern audit | head -n 3
echo "✔ dev environment ready: source .venv/bin/activate"
