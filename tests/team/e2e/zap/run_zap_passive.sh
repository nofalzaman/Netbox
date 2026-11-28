#!/usr/bin/env bash
# OWASP ZAP in PASSIVE mode while Playwright runs both workflows. Needs Docker. NetBox must be running.
# Usage (from tests/team/e2e):  NB_HOST=<this machine's LAN IP or hostname> ./zap/run_zap_passive.sh
# Chromium does not send localhost traffic through a proxy, so use the machine's IP/hostname (not 127.0.0.1) as NB_HOST.
set -euo pipefail
NB_HOST="${NB_HOST:?set NB_HOST to the machine IP/hostname that NetBox is reachable on}"
mkdir -p results
docker rm -f zap >/dev/null 2>&1 || true
docker run -d --name zap --network host -u zap ghcr.io/zaproxy/zaproxy:stable zap.sh -daemon -host 0.0.0.0 -port 8090 \
  -config api.disablekey=true -config api.addrs.addr.name=.* -config api.addrs.addr.regex=true >/dev/null
for i in $(seq 1 60); do curl -sf http://127.0.0.1:8090/JSON/core/view/version/ >/dev/null && break; sleep 2; done
export NB_URL="http://${NB_HOST}:8000" ZAP_PROXY="http://127.0.0.1:8090"
npx playwright test tests/uc1_create_rack.spec.ts tests/uc2_mount_device.spec.ts tests/usability.spec.ts   # both workflows through the proxy
for i in $(seq 1 60); do n=$(curl -s http://127.0.0.1:8090/JSON/pscan/view/recordsToScan/ | python3 -c "import sys,json;print(json.load(sys.stdin)['recordsToScan'])"); [ "$n" = "0" ] && break; sleep 2; done   # wait for passive scan queue
curl -s "http://127.0.0.1:8090/JSON/alert/view/alerts/?baseurl=http://${NB_HOST}:8000" > results/zap_alerts.json
python3 - <<'PY'
import json, collections
al = json.load(open('results/zap_alerts.json'))['alerts']; c = collections.Counter((a['risk'], a['alert']) for a in al)
print('ZAP passive alerts:', len(al)); [print(f'  {r:14s} x{n:3d} {name}') for (r, name), n in sorted(c.items())]
PY
docker rm -f zap >/dev/null
