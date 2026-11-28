#!/usr/bin/env bash
# Re-execute only the previously SURVIVED mutants of each session (after adding tests) and print the updated summary.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE/../../netbox"; OUT="${OUT:-$HERE/mutation/results}"
if [ -z "${CI:-}" ]; then service postgresql start >/dev/null 2>&1; service redis-server start >/dev/null 2>&1; for i in $(seq 1 30); do pg_isready -q -h 127.0.0.1 -p 5432 && break; sleep 1; done; fi
trap 'git checkout -q -- dcim/models/racks.py dcim/models/devices.py' EXIT
for name in racks devices racks2 devices2; do
  python - "$OUT/$name.sqlite" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1]); n = c.execute("delete from work_results where test_outcome='SURVIVED'").rowcount; c.commit(); print('re-queued', n)
PY
  cosmic-ray exec "$HERE/mutation/$name.toml" "$OUT/$name.sqlite"
  git checkout -q -- dcim/models/racks.py dcim/models/devices.py
done
python "$HERE/mutation/summarize.py" "$OUT"
