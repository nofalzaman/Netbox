import os, uuid, json, pathlib, pytest, requests
BASE = os.environ.get('NB_URL', 'http://127.0.0.1:8000')
GEN = pathlib.Path(__file__).resolve().parents[1] / 'generated'

def hdr(user):
    return {'Authorization': 'Token sqe' + user.ljust(37, 'x')[:37], 'Content-Type': 'application/json', 'Accept': 'application/json'}

class Api:
    def __init__(self, user): self.h = hdr(user)
    def get(self, p, **kw): return requests.get(BASE + p, headers=self.h, timeout=20, **kw)
    def post(self, p, body): return requests.post(BASE + p, headers=self.h, json=body, timeout=20)
    def patch(self, p, body): return requests.patch(BASE + p, headers=self.h, json=body, timeout=20)
    def delete(self, p): return requests.delete(BASE + p, headers=self.h, timeout=20)

@pytest.fixture(scope='session')
def tech(): return Api('technician')
@pytest.fixture(scope='session')
def auditor(): return Api('auditor')
@pytest.fixture(scope='session')
def admin(): return Api('sqe_admin')

@pytest.fixture(scope='session')
def ids(tech):
    def one(path):
        r = tech.get(path).json()['results']; assert r, path; return r[0]['id']
    return dict(site=one('/api/dcim/sites/?slug=sqe-test-site'), device_type_2u=one('/api/dcim/device-types/?slug=server-2u'),
                device_type_1u=one('/api/dcim/device-types/?slug=server-1u'), role=one('/api/dcim/device-roles/?slug=server'))

def uniq(prefix='t'): return f'{prefix}-{uuid.uuid4().hex[:8]}'

@pytest.fixture
def make_rack(tech, ids):
    created = []
    def _mk(u_height=12, **kw):
        r = tech.post('/api/dcim/racks/', dict(name=uniq('rack'), site=ids['site'], u_height=u_height, status='active', **kw))
        assert r.status_code == 201, r.text; created.append(r.json()['id']); return r.json()
    yield _mk
    for rid in reversed(created):  # devices first (rack delete cascades PROTECT? remove devices explicitly)
        for d in tech.get(f'/api/dcim/devices/?rack_id={rid}&limit=100').json()['results']: tech.delete(f"/api/dcim/devices/{d['id']}/")
        tech.delete(f'/api/dcim/racks/{rid}/')

@pytest.fixture
def make_device(tech, ids):
    created = []
    def _mk(rack, position, face='front', dtype='device_type_2u', expect=201):
        r = tech.post('/api/dcim/devices/', dict(name=uniq('dev'), device_type=ids[dtype], role=ids['role'], site=ids['site'], rack=rack, position=position, face=face, status='active'))
        if r.status_code == 201: created.append(r.json()['id'])
        assert r.status_code == expect, r.text; return r
    yield _mk
    for did in created: tech.delete(f'/api/dcim/devices/{did}/')

def load_cases(op):
    f = GEN / f'{op}.json'
    d = json.loads(f.read_text()); return d['path'], [pytest.param(c, id=c['id']) for c in d['cases']]
