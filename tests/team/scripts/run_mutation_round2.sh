#!/usr/bin/env bash
# Mutation testing of the business-rule module with Cosmic Ray (+ custom operators in tests/team/mutation/cr_netbox_ops).
# Cosmic Ray edits source files in place, so they are ALWAYS restored from git at exit.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE/../../netbox"
OUT="${OUT:-$HERE/mutation/results}"; mkdir -p "$OUT"
# Services must be up, otherwise every test run fails on DB connection and EVERY mutant looks "killed".
service postgresql start >/dev/null 2>&1 || true; service redis-server start >/dev/null 2>&1 || true
for i in $(seq 1 30); do pg_isready -q -h 127.0.0.1 -p 5432 && break; sleep 1; done
trap 'git checkout -q -- dcim/models/racks.py dcim/models/devices.py' EXIT
run() { name=$1; shift
  # Prepare/migrate the test DB outside Cosmic Ray's per-test timeout.
  python manage.py test ../tests/team/unit --keepdb --noinput --failfast
  # Baseline gate: the unmutated suite must pass, or the mutation score is meaningless.
  cosmic-ray baseline "$HERE/mutation/$name.toml" || { echo "BASELINE FAILED for $name - aborting"; exit 1; }
  rm -f "$OUT/$name.sqlite"
  cosmic-ray init "$HERE/mutation/$name.toml" "$OUT/$name.sqlite" >/dev/null
  python "$HERE/mutation/prune.py" "$OUT/$name.sqlite" "$@"
  cosmic-ray exec "$HERE/mutation/$name.toml" "$OUT/$name.sqlite"
  git checkout -q -- dcim/models/racks.py dcim/models/devices.py
  cr-report "$OUT/$name.sqlite" --show-pending > "$OUT/$name.report.txt"
  cr-rate "$OUT/$name.sqlite" | tee "$OUT/$name.rate.txt"
}
case "${1:-all}" in
  all)
    ROUND=2 run racks2 427-473 499-505 573-611
    ROUND=2 run devices2 843-931
    ;;
  racks2) ROUND=2 run racks2 427-473 499-505 573-611 ;;
  devices2) ROUND=2 run devices2 843-931 ;;
  *) echo "Usage: $0 [racks2|devices2]" >&2; exit 2 ;;
esac
python "$HERE/mutation/summarize.py" "$OUT"
