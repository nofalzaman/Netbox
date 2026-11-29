"""Controlled failure-and-recovery test for a state-changing operation (WF2 device placement).
Fault injection: the Redis dependency (cache/queue used by every NetBox write) is stopped before the write is sent.
Steps: (1) outage, write fails; (2) persisted state is verified directly in PostgreSQL (no partial record);
       (3) dependency restored; (4) the SAME request is retried -> exactly one record; (5) a further repeat creates no duplicate.
Environment: RECOVERY_STOP_CMD / RECOVERY_START_CMD (default: `service redis-server stop|start`, needs root)."""
import os, subprocess, time, uuid, pytest, requests, psycopg

B = os.environ.get('NB_URL', 'http://127.0.0.1:8000')
STOP = os.environ.get('RECOVERY_STOP_CMD', 'service redis-server stop')
START = os.environ.get('RECOVERY_START_CMD', 'service redis-server start')
CHECK = os.environ.get('RECOVERY_CHECK_CMD', 'redis-cli ping')
H = {'Authorization': 'Token sqe' + 'technician'.ljust(37, 'x')[:37], 'Content-Type': 'application/json', 'Accept': 'application/json'}
DSN = os.environ.get('NB_DSN', 'host=127.0.0.1 dbname=netbox user=netbox password=netbox_pw')

def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def db_count(sql, args=()):
    with psycopg.connect(DSN) as c: return c.execute(sql, args).fetchone()[0]
def wait_up(timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        try:
            if requests.get(B + '/api/status/', headers=H, timeout=5).status_code == 200: return True
        except Exception: pass
        time.sleep(1)
    return False

def test_REC_001_dependency_outage_then_retry_gives_exactly_one_record():
    g = lambda p: requests.get(B + p, headers=H).json()['results'][0]['id']
    site, dt, role = g('/api/dcim/sites/?slug=sqe-test-site'), g('/api/dcim/device-types/?slug=server-2u'), g('/api/dcim/device-roles/?slug=server')
    rack = requests.post(B + '/api/dcim/racks/', headers=H, json=dict(name='rec-' + uuid.uuid4().hex[:6], site=site, u_height=12, status='active')).json()['id']
    name = 'rec-dev-' + uuid.uuid4().hex[:8]
    body = dict(name=name, device_type=dt, role=role, site=site, rack=rack, position=10, face='front', status='active')
    cnt = lambda: db_count('select count(*) from dcim_device where name=%s', (name,))
    stopped = False
    try:
        assert cnt() == 0
        assert sh(CHECK).returncode == 0, 'dependency probe must succeed before fault injection'
        assert sh(STOP).returncode == 0, 'could not stop the dependency (need root, or set RECOVERY_STOP_CMD)'; stopped = True; time.sleep(1)
        assert sh(CHECK).returncode != 0, 'dependency is still reachable; fault injection did not occur'
        print('OUTAGE CONFIRMED: Redis is unreachable')
        r = requests.post(B + '/api/dcim/devices/', headers=H, json=body, timeout=60)
        assert r.status_code >= 500, f'write during outage should fail, got {r.status_code}'        # (1) failure
        ctype = r.headers.get('Content-Type', '')                                                     # recorded for the report (DEF-003)
        print(f'OUTAGE RESPONSE: {r.status_code} content-type={ctype}')
        assert cnt() == 0, 'partial record persisted after failed write'                               # (2) atomicity: nothing persisted
        assert sh(START).returncode == 0; stopped = False; assert wait_up(), 'application did not recover after the dependency came back'   # (3) restore
        print('SERVICE RESTORED: application status is healthy')
        assert cnt() == 0                                                                              # still nothing after restore
        r2 = requests.post(B + '/api/dcim/devices/', headers=H, json=body); assert r2.status_code == 201, r2.text        # (4) retry succeeds
        assert cnt() == 1
        d = requests.get(B + f"/api/dcim/devices/{r2.json()['id']}/", headers=H).json()
        assert d['rack']['id'] == rack and float(d['position']) == 10 and d['face']['value'] == 'front'              # final state correct
        r3 = requests.post(B + '/api/dcim/devices/', headers=H, json=body); assert r3.status_code == 400             # (5) repeat: rejected,
        assert cnt() == 1                                                                              # no duplicate
        print('RETRY: 201, persisted count=1; REPEAT: 400, persisted count=1 (no duplicate)')
    finally:
        if stopped: sh(START); wait_up()
        for dv in requests.get(B + f'/api/dcim/devices/?rack_id={rack}&limit=100', headers=H).json().get('results', []): requests.delete(B + f"/api/dcim/devices/{dv['id']}/", headers=H)
        requests.delete(B + f'/api/dcim/racks/{rack}/', headers=H)
