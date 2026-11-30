#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PROJECT_ROOT="$(pwd)"
TASK_ENV="$PROJECT_ROOT/tasks/y8-rubiks-cube-3d/environment"
compose() { docker compose -p webgame-oracle -f "$TASK_ENV/docker-compose.yaml" -f "$PROJECT_ROOT/dev-tests/compose.yaml" -f "$PROJECT_ROOT/dev-tests/oracle-overlay.yaml" "$@"; }
trap 'compose down -v >/dev/null 2>&1' EXIT
compose up -d --no-build --wait --wait-timeout 180
compose exec -T --user root main python3 - <<'PY'
import json,socket
sock=socket.socket(socket.AF_UNIX);sock.settimeout(120);sock.connect('/trusted/admin.sock')
sock.sendall(b'oracle\n')
with sock.makefile('rb') as f:reply=json.loads(f.readline())
assert reply.get('ok'),reply
print(json.dumps(reply))
PY
compose exec -T --user root -e ALLOW_ORACLE=1 main /tests/test.sh
mkdir -p artifacts/container-oracle
compose cp main:/logs/verifier/. artifacts/container-oracle/
python3 - <<'PY'
import json
from pathlib import Path
p=Path('artifacts/container-oracle')
assert float((p/'reward.txt').read_text())==1
assert json.loads((p/'evidence.json').read_text())['oracle_used'] is True
print('Native container Oracle score: 1.0; tagged private, not model gameplay')
PY
