#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
UV="${UV_BIN:-uv}"
"$UV" venv .venv
"$UV" pip install --python .venv/bin/python harbor==0.27.0
"$UV" venv .venv-runtime
"$UV" pip install --python .venv-runtime/bin/python -r tasks/y8-rubiks-cube-3d/environment/runtime/requirements.lock
