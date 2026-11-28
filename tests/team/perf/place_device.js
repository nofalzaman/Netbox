// k6 workload: POST /api/dcim/devices/ (WF2 placement) - one valid 2U placement at U1 in the VU's own rack, then cleanup DELETE.
// Limits are fixed BEFORE running (see docs/11): VUS=1 -> p95 <= 500 ms; VUS=5 -> p95 <= 1000 ms; unexpected failures < 1%.
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';
const BASE = __ENV.NB_URL || 'http://127.0.0.1:8000';
const VUS = parseInt(__ENV.VUS || '1');
const P95 = __ENV.P95_LIMIT_MS || '500';
const FAIL = __ENV.FAIL_LIMIT || '0.01';
const TOKEN = 'sqe' + 'technician'.padEnd(37, 'x').slice(0, 37);
const H = { Authorization: `Token ${TOKEN}`, 'Content-Type': 'application/json', Accept: 'application/json' };
const unexpected = new Rate('unexpected_failures');

export const options = {
  scenarios: {   // 10 s warm-up to reach the chosen VU count, then 60 s measured at that constant number of users
    warmup:   { executor: 'constant-vus', vus: VUS, duration: '10s', exec: 'work', env: { PHASE: 'warmup' }, tags: { phase: 'warmup' } },
    measured: { executor: 'constant-vus', vus: VUS, duration: '60s', startTime: '10s', exec: 'work', env: { PHASE: 'measured' }, tags: { phase: 'measured' } },
  },
  thresholds: {
    'http_req_duration{name:place,phase:measured}': [`p(95)<${P95}`],
    'unexpected_failures{phase:measured}': [`rate<${FAIL}`],
    'http_reqs{name:place,phase:measured}': ['count>=0'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'max'],
};

const jget = (p) => http.get(`${BASE}${p}`, { headers: H, tags: { name: 'setup' } }).json();
export function setup() {
  const site = jget('/api/dcim/sites/?slug=sqe-test-site').results[0].id;
  const dt = jget('/api/dcim/device-types/?slug=server-2u').results[0].id;
  const role = jget('/api/dcim/device-roles/?slug=server').results[0].id;
  const racks = [];
  for (let i = 0; i < 2 * VUS; i++) {   // separate racks for warm-up VUs and measured VUs (they must never collide)
    const r = http.post(`${BASE}/api/dcim/racks/`, JSON.stringify({ name: `perf-${Date.now()}-${i}`, site, u_height: 12, status: 'active' }), { headers: H, tags: { name: 'setup' } });
    racks.push(r.json().id);
  }
  return { site, dt, role, racks };
}
export function work(d) {
  const phase = __ENV.PHASE;
  const rack = d.racks[(__VU - 1) % d.racks.length];   // __VU is unique per scenario: warm-up uses 1..VUS, measured VUS+1..2*VUS
  const body = JSON.stringify({ name: `perf-${__VU}-${__ITER}-${Date.now()}`, device_type: d.dt, role: d.role, site: d.site, rack, position: 1, face: 'front', status: 'active' });
  const res = http.post(`${BASE}/api/dcim/devices/`, body, { headers: H, tags: { name: 'place', phase }, responseCallback: http.expectedStatuses(201) });
  const ok = check(res, { 'placement created (201)': (r) => r.status === 201 });
  unexpected.add(!ok, { phase });
  if (res.status === 201) http.del(`${BASE}/api/dcim/devices/${res.json().id}/`, null, { headers: H, tags: { name: 'cleanup', phase } });
}
export function teardown(d) {
  for (const r of d.racks) {
    const devs = http.get(`${BASE}/api/dcim/devices/?rack_id=${r}&limit=100`, { headers: H, tags: { name: 'setup' } }).json().results || [];
    for (const dv of devs) http.del(`${BASE}/api/dcim/devices/${dv.id}/`, null, { headers: H, tags: { name: 'setup' } });
    http.del(`${BASE}/api/dcim/racks/${r}/`, null, { headers: H, tags: { name: 'setup' } });
  }
}
