#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Keep credentials outside the repository; Harbor resolves the existing login.
export CODEX_FORCE_AUTH_JSON=1
exec .venv/bin/harbor run -p tasks/y8-rubiks-cube-3d -a codex -m "${MODEL:-openai/gpt-6.1-sol}" --ak version=0.164.0 --ak web_search=disabled --effort medium --jobs-dir jobs --job-name "${JOB_NAME:-model-trial}" "$@"
