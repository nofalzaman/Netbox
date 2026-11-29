#!/usr/bin/env bash
# Runs the k6 workload: 1 VU x2 runs and 5 VUs x2 runs (each: 10 s warm-up + 60 s measured), same build/machine/data.
# Usage: K6=/path/to/k6 perf/run_perf.sh   (NetBox must be running; this script starts it when START_NETBOX=1)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
K6="${K6:-k6}"
k6_version="$("$K6" version)"
if [ "${START_NETBOX:-0}" = "1" ]; then
    "$HERE/../scripts/start.sh"
    server='Django runserver --noreload'
else
    server="${PERF_SERVER_DESCRIPTION:?describe the running server and services in PERF_SERVER_DESCRIPTION}"
fi

if [ -n "${PERF_OUT:-}" ]; then
    OUT="$PERF_OUT"
    mkdir "$OUT"
else
    OUT="$(mktemp -d "$HERE/results.XXXXXX")"
fi
echo "Run artifacts: $OUT"
{
    echo "date: $(date -u +%FT%TZ)"
    echo "k6: $k6_version"
    echo "kernel: $(uname -sr)"
    echo "cpus: $(nproc)"
    echo "mem: $(free -m | awk '/Mem/{print $2" MB"}')"
    echo "python: $(python3 --version)"
    echo "checkout commit: $(git -C "$HERE/../../.." rev-parse HEAD)"
    echo "baseline: 7d897955c5a3185bae6e33a8fa47f5fe2e2375fe"
    echo "server: $server"
} > "$OUT/environment.txt"

threshold_failure=0
run() {
    local vus="$1" repetition="$2" p95="$3" status=0 run_path
    run_path="$OUT/run_${vus}vu_${repetition}"
    VUS=$vus P95_LIMIT_MS=$p95 FAIL_LIMIT=0.01 "$K6" run --quiet \
        --summary-export "$run_path.summary.json" --out "json=$run_path.raw.json.gz" \
        "$HERE/place_device.js" > "$run_path.log" 2>&1 || status=$?
    printf 'run %s VU #%s exit=%s\n' "$vus" "$repetition" "$status" | tee -a "$OUT/run_status.log"
    case "$status" in
        0) ;;
        99) threshold_failure=99 ;;
        *) echo "k6 aborted. See $run_path.log" >&2; exit "$status" ;;
    esac
    test -s "$run_path.summary.json" && test -s "$run_path.raw.json.gz" || {
        echo "Incomplete evidence for $run_path" >&2
        exit 1
    }
}

run 1 1 500
run 1 2 500
run 5 1 1000
run 5 2 1000
python3 "$HERE/summarize.py" "$OUT" | tee "$OUT/summary.md"
exit "$threshold_failure"
