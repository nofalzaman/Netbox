#!/usr/bin/env bash
# OWASP ZAP in PASSIVE mode while Playwright runs both workflows. Needs Docker. NetBox must be running.
# Usage (from tests/team/e2e on Linux): ./zap/run_zap_passive.sh
# Playwright's Chromium configuration disables the implicit proxy bypass for loopback.
set -euo pipefail
NB_HOST="${NB_HOST:-127.0.0.1}"
ZAP_PORT="${ZAP_PORT:-8090}"
ZAP_URL="http://127.0.0.1:${ZAP_PORT}"
mkdir -p results
zap_id="$(docker run -d --rm --network host -u zap ghcr.io/zaproxy/zaproxy:stable zap.sh \
    -daemon -host 127.0.0.1 -port "$ZAP_PORT" -config api.disablekey=true)"
trap 'docker stop "$zap_id" >/dev/null' EXIT

wait_for_zap() {
    for attempt in $(seq 1 60); do
        if "$@"; then return 0; fi
        sleep 2
    done
    echo "Timed out waiting for ZAP" >&2
    return 1
}

zap_ready() {
    curl -sf "$ZAP_URL/JSON/core/view/version/" >/dev/null
}

passive_queue_empty() {
    curl -sf "$ZAP_URL/JSON/pscan/view/recordsToScan/" |
        python3 -c 'import json, sys; sys.exit(int(json.load(sys.stdin)["recordsToScan"]) != 0)'
}

wait_for_zap zap_ready
export NB_URL="http://${NB_HOST}:8000" ZAP_PROXY="$ZAP_URL"
browser_status=0
npx playwright test tests/uc1_create_rack.spec.ts tests/uc2_mount_device.spec.ts tests/usability.spec.ts || browser_status=$?
wait_for_zap passive_queue_empty
curl -fsS --get --data-urlencode "baseurl=$NB_URL" "$ZAP_URL/JSON/alert/view/alerts/" > results/zap_alerts.json
python3 - <<'PY'
import json, collections
al = json.load(open('results/zap_alerts.json'))['alerts']; c = collections.Counter((a['risk'], a['alert']) for a in al)
print('ZAP passive alerts:', len(al)); [print(f'  {r:14s} x{n:3d} {name}') for (r, name), n in sorted(c.items())]
PY
exit "$browser_status"
