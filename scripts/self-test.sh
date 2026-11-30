#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PROJECT_ROOT="$(pwd)"
TASK_ENV="$PROJECT_ROOT/tasks/y8-rubiks-cube-3d/environment"
compose() { docker compose -p webgame-selftest -f "$TASK_ENV/docker-compose.yaml" -f "$PROJECT_ROOT/dev-tests/compose.yaml" "$@"; }
trap 'compose down -v >/dev/null 2>&1' EXIT
compose up -d --no-build --wait --wait-timeout 180
mkdir -p artifacts/container-tests
# Prove the unprivileged agent cannot access trusted evidence or verdicts.
compose exec -T --user agent main python3 - <<'PY'
from pathlib import Path
for p in ['/trusted/admin.sock','/trusted/evidence.json','/logs/verifier/reward.txt']:
 try:
  if p.endswith('.sock'):
   import socket
   s=socket.socket(socket.AF_UNIX);s.connect(p)
  else:Path(p).write_text('1.0')
 except (PermissionError,OSError):pass
 else:raise SystemExit('isolation failure: '+p)
print('agent cannot access trusted socket, evidence, or reward')
PY
compose exec -T game python - <<'PY'
import socket
for target in [('1.1.1.1',443),('8.8.8.8',53)]:
 try:
  s=socket.create_connection(target,timeout=3);s.close()
 except OSError:continue
 raise SystemExit('public egress is reachable')
print('game public egress denied at container network layer')
PY
compose cp "$PROJECT_ROOT/dev-tests/mcp_smoke.py" game:/tmp/mcp_smoke.py
compose exec -T game python /tmp/mcp_smoke.py http://127.0.0.1:8000/mcp > artifacts/container-tests/mcp-smoke.json
compose exec -T --user root main /tests/test.sh
compose cp main:/logs/verifier/. artifacts/container-tests/

python3 - <<'PYTEST'
import json
from pathlib import Path
p=Path('artifacts/container-tests/evidence.json');e=json.loads(p.read_text())
assert e['calls']==3
assert sum(r['reason']=='initial' for r in e['snapshots'])==1
Path('artifacts/container-tests/isolation.json').write_text(json.dumps({
 'agent_private_socket_denied': True,
 'agent_state_write_denied': True,
 'agent_reward_write_denied': True,
 'game_public_egress_denied': True,
 'same_browser_after_reconnect': True,
 'cumulative_gui_calls': e['calls']
},indent=2)+'\n')
PYTEST
