#!/usr/bin/env bash
# Resume round 2 after an interrupted run: pending racks2 mutants, then the devices2 session. Source always restored.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE/../../netbox"; OUT="$HERE/mutation/results"
if [ -z "${CI:-}" ]; then service postgresql start >/dev/null 2>&1; service redis-server start >/dev/null 2>&1; for i in $(seq 1 30); do pg_isready -q -h 127.0.0.1 -p 5432 && break; sleep 1; done; fi
trap 'git checkout -q -- dcim/models/racks.py dcim/models/devices.py' EXIT
cosmic-ray baseline "$HERE/mutation/racks2.toml" || { echo BASELINE FAILED; exit 1; }
cosmic-ray exec "$HERE/mutation/racks2.toml" "$OUT/racks2.sqlite"; git checkout -q -- dcim/models/racks.py
rm -f "$OUT/devices2.sqlite"; cosmic-ray init "$HERE/mutation/devices2.toml" "$OUT/devices2.sqlite" >/dev/null
ROUND=2 python "$HERE/mutation/prune.py" "$OUT/devices2.sqlite" 843-931
cosmic-ray exec "$HERE/mutation/devices2.toml" "$OUT/devices2.sqlite"; git checkout -q -- dcim/models/devices.py
python "$HERE/mutation/summarize.py" "$OUT"
echo ROUND2_DONE
