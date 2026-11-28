#!/usr/bin/env bash
# Runs the k6 workload: 1 VU x2 runs and 5 VUs x2 runs (each: 10 s warm-up + 60 s measured), same build/machine/data.
# Usage: K6=/path/to/k6 perf/run_perf.sh   (NetBox must be running; this script starts it when START_NETBOX=1)
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$HERE/results"; mkdir -p "$OUT"; K6="${K6:-k6}"
if [ "${START_NETBOX:-0}" = "1" ]; then "$HERE/../scripts/start.sh" | head -1; fi
{ echo "date: $(date -u +%FT%TZ)"; echo "k6: $($K6 version | head -1)"; echo "kernel: $(uname -sr)"; echo "cpus: $(nproc)"; echo "mem: $(free -m | awk '/Mem/{print $2" MB"}')";
  echo "python: $(python3 --version)"; echo "netbox commit: $(git -C "$HERE/../../.." rev-parse HEAD)"; echo "baseline: 7d897955c5a3185bae6e33a8fa47f5fe2e2375fe";
  echo "server: Django runserver --noreload (dev server, single process), PostgreSQL 16, Redis local"; } > "$OUT/environment.txt"
run() { vus=$1; n=$2; p95=$3
  VUS=$vus P95_LIMIT_MS=$p95 FAIL_LIMIT=0.01 "$K6" run --quiet --summary-export "$OUT/run_${vus}vu_${n}.summary.json" --out "json=$OUT/run_${vus}vu_${n}.raw.json.gz" "$HERE/place_device.js" > "$OUT/run_${vus}vu_${n}.log" 2>&1
  echo "run ${vus}vu #${n} exit=$?" ; }
run 1 1 500; run 1 2 500; run 5 1 1000; run 5 2 1000
python3 "$HERE/summarize.py" "$OUT" | tee "$OUT/summary.md"
