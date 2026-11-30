#!/bin/sh
set -eu
mkdir -p /logs/verifier /logs/agent /logs/artifacts
chown root:root /logs/verifier
chmod 700 /logs/verifier
chown -R agent:agent /workspace /logs/agent /logs/artifacts
exec "$@"
