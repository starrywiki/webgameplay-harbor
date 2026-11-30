#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 scripts/prepare_assets.py
docker build -t harbor-webgame-agent:local -f tasks/y8-rubiks-cube-3d/environment/Dockerfile tasks/y8-rubiks-cube-3d/environment
docker build -t harbor-webgame-runtime:local -f tasks/y8-rubiks-cube-3d/environment/Runtime.Dockerfile tasks/y8-rubiks-cube-3d/environment
