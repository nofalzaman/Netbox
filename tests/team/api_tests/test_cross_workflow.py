"""Cross-workflow API/integration tests: WF1 (rack) x WF2 (device placement) on the shared rack record.
Covers rule rejections, invalid transitions, repeated requests, permissions and read-back after success AND rejection."""
import pytest, requests
from conftest import BASE, uniq

def devices_in(api, rack_id): return api.get(f'/api/dcim/devices/?rack_id={rack_id}&limit=100').json()['results']
def rack_of(api, rid): return api.get(f'/api/dcim/racks/{rid}/').json()
def body(ids, rack=None, pos=None, face=None, dtype='device_type_2u', **kw):
    b = dict(name=uniq('dev'), device_type=ids[dtype], role=ids['role'], site=ids['site'], status='active', **kw)
    if rack is not None: b['rack'] = rack
    if pos is not None: b['position'] = pos
    if face is not None: b['face'] = face
    return b

# ---- WF1 -> WF2 flow with read-back (FR-01, FR-04, FR-07)
def test_API_X_001_create_rack_then_place_server_and_read_back(tech, ids, make_rack, make_device):
    rk = make_rack(12); assert rk['u_height'] == 12 and rack_of(tech, rk['id'])['device_count'] == 0
    r = make_device(rk['id'], 10)
    got = tech.get(f"/api/dcim/devices/{r.json()['id']}/").json()
    assert got['rack']['id'] == rk['id'] and float(got['position']) == 10 and got['face']['value'] == 'front'
    assert rack_of(tech, rk['id'])['device_count'] == 1
    elev = tech.get(f"/api/dcim/racks/{rk['id']}/elevation/?face=front&limit=200").json()['results']
    occ = {u['name'] for u in elev if u.get('device')}
    assert {'U10', 'U11'} <= occ and 'U12' not in occ and 'U9' not in occ

# ---- boundary: 2U server start 10 / 11 / 12 in separate fresh racks (BR-2, 3-point BVA at the top edge)
@pytest.mark.parametrize('pos,code', [(10, 201), (11, 201), (12, 400)])
def test_API_X_002_top_edge_boundary(pos, code, tech, ids, make_rack, make_device):
    rk = make_rack(12); r = tech.post('/api/dcim/devices/', body(ids, rk['id'], pos, 'front'))
    assert r.status_code == code, r.text
    n = len(devices_in(tech, rk['id'])); assert n == (1 if code == 201 else 0)
    if code == 201: tech.delete(f"/api/dcim/devices/{r.json()['id']}/")
    else: assert 'position' in r.json()

# ---- rejection leaves original placement unchanged (FR-08, risk R5)
def test_API_X_003_overlap_rejected_and_original_unchanged(tech, ids, make_rack, make_device):
    rk = make_rack(12); first = make_device(rk['id'], 10).json()
    r = tech.post('/api/dcim/devices/', body(ids, rk['id'], 11, 'front'))
    assert r.status_code == 400 and 'already occupied' in r.json()['position'][0]
    devs = devices_in(tech, rk['id']); assert len(devs) == 1 and devs[0]['id'] == first['id'] and float(devs[0]['position']) == 10

def test_API_X_004_adjacent_placements_allowed(tech, ids, make_rack, make_device):
    rk = make_rack(12); make_device(rk['id'], 10); make_device(rk['id'], 8); make_device(rk['id'], 1)
    assert len(devices_in(tech, rk['id'])) == 3

def test_API_X_005_full_depth_device_blocks_rear_face(tech, ids, make_rack, make_device):
    rk = make_rack(12); make_device(rk['id'], 10, 'front')
    assert tech.post('/api/dcim/devices/', body(ids, rk['id'], 10, 'rear')).status_code == 400

def test_API_X_006_delete_device_frees_units(tech, ids, make_rack, make_device):
    rk = make_rack(12); d = make_device(rk['id'], 10).json()
    assert tech.delete(f"/api/dcim/devices/{d['id']}/").status_code == 204
    make_device(rk['id'], 10)

# ---- repeated requests / no duplicates (risk R7)
def test_API_X_007_repeated_identical_placement_does_not_duplicate(tech, ids, make_rack):
    rk = make_rack(12); b = body(ids, rk['id'], 10, 'front')
    r1 = tech.post('/api/dcim/devices/', b); r2 = tech.post('/api/dcim/devices/', b)
    assert (r1.status_code, r2.status_code) == (201, 400) and len(devices_in(tech, rk['id'])) == 1
    tech.delete(f"/api/dcim/devices/{r1.json()['id']}/")

def test_API_X_008_repeated_patch_is_idempotent(tech, ids, make_rack, make_device):
    rk = make_rack(12); d = make_device(rk['id'], 10).json()
    for _ in range(2): assert tech.patch(f"/api/dcim/devices/{d['id']}/", {'position': 4}).status_code == 200
    assert float(tech.get(f"/api/dcim/devices/{d['id']}/").json()['position']) == 4 and len(devices_in(tech, rk['id'])) == 1

def test_API_X_009_duplicate_rack_name_same_location_rejected(tech, admin, ids):
    loc = admin.post('/api/dcim/locations/', {'name': uniq('loc'), 'slug': uniq('loc'), 'site': ids['site'], 'status': 'active'}).json()['id']
    nm = uniq('rk'); mk = lambda: tech.post('/api/dcim/racks/', dict(name=nm, site=ids['site'], location=loc, u_height=12, status='active'))
    r1, r2 = mk(), mk()
    try: assert (r1.status_code, r2.status_code) == (201, 400)
    finally:
        for r in (r1, r2):
            if r.status_code == 201: tech.delete(f"/api/dcim/racks/{r.json()['id']}/")
        admin.delete(f'/api/dcim/locations/{loc}/')

@pytest.mark.xfail(strict=True, reason='DEF-002: same rack name accepted twice at one site when location is empty (unique constraint is per location)')
def test_API_X_010_duplicate_rack_name_no_location_should_be_rejected(tech, ids):
    nm = uniq('rk'); mk = lambda: tech.post('/api/dcim/racks/', dict(name=nm, site=ids['site'], u_height=12, status='active'))
    r1, r2 = mk(), mk()
    try: assert r2.status_code == 400
    finally:
        for r in (r1, r2):
            if r.status_code == 201: tech.delete(f"/api/dcim/racks/{r.json()['id']}/")

# ---- shared record: rack height change constrained by placed devices (FR-13, BR-3)
def test_API_X_011_shrink_below_device_rejected_and_rack_unchanged(tech, ids, make_rack, make_device):
    rk = make_rack(12); make_device(rk['id'], 11)
    r = tech.patch(f"/api/dcim/racks/{rk['id']}/", {'u_height': 11})
    assert r.status_code == 400 and 'at least 12' in r.json()['u_height'][0]
    assert rack_of(tech, rk['id'])['u_height'] == 12 and len(devices_in(tech, rk['id'])) == 1

def test_API_X_012_resize_to_exact_fit_and_grow_allowed(tech, ids, make_rack, make_device):
    rk = make_rack(14); make_device(rk['id'], 11)
    assert tech.patch(f"/api/dcim/racks/{rk['id']}/", {'u_height': 12}).status_code == 200
    assert tech.patch(f"/api/dcim/racks/{rk['id']}/", {'u_height': 20}).status_code == 200
    assert rack_of(tech, rk['id'])['u_height'] == 20

def test_API_X_013_shrink_empty_rack_to_minimum_allowed(tech, make_rack):
    rk = make_rack(12); assert tech.patch(f"/api/dcim/racks/{rk['id']}/", {'u_height': 1}).status_code == 200

# ---- state transitions (BR-3): S0 unracked, S1 racked/unpositioned, S2 mounted
def test_API_X_014_allowed_state_transitions(tech, ids, make_rack):
    rk = make_rack(12); r = tech.post('/api/dcim/devices/', body(ids)); assert r.status_code == 201            # S0
    did = r.json()['id']; U = f'/api/dcim/devices/{did}/'
    try:
        assert tech.patch(U, {'rack': rk['id']}).status_code == 200                                              # S0 -> S1
        assert tech.patch(U, {'rack': None}).status_code == 200                                                  # S1 -> S0
        assert tech.get(U).json()['rack'] is None
        assert tech.patch(U, {'rack': rk['id']}).status_code == 200                                              # S0 -> S1
        assert tech.patch(U, {'position': 10, 'face': 'front'}).status_code == 200                               # S1 -> S2
        assert tech.patch(U, {'position': 5}).status_code == 200                                                 # S2 -> S2 (move)
        assert float(tech.get(U).json()['position']) == 5
        assert tech.patch(U, {'position': None, 'face': None}).status_code == 200                                # S2 -> S1
        assert tech.patch(U, {'position': 3, 'face': 'rear'}).status_code == 200                                 # S1 -> S2
        assert tech.patch(U, {'rack': None, 'position': None, 'face': None}).status_code == 200                  # S2 -> S0
        assert tech.patch(U, {'rack': rk['id'], 'position': 1, 'face': 'front'}).status_code == 200              # S0 -> S2
    finally: tech.delete(U)

def test_API_X_015_disallowed_transitions_rejected_state_unchanged(tech, ids, make_rack, make_device):
    rack = make_rack(12)
    created = tech.post('/api/dcim/devices/', body(ids))
    assert created.status_code == 201, created.text
    unmounted_url = f"/api/dcim/devices/{created.json()['id']}/"

    def assert_placement(url, rack_id, position, face):
        response = tech.get(url)
        assert response.status_code == 200, response.text
        device = response.json()
        assert (device['rack']['id'] if device['rack'] else None) == rack_id
        assert (float(device['position']) if device['position'] is not None else None) == position
        assert (device['face']['value'] if device['face'] else None) == face

    try:
        assert_placement(unmounted_url, None, None, None)
        assert tech.patch(unmounted_url, {'position': 5, 'face': 'front'}).status_code == 400
        assert_placement(unmounted_url, None, None, None)

        assert tech.patch(unmounted_url, {'rack': rack['id']}).status_code == 200
        assert_placement(unmounted_url, rack['id'], None, None)
        assert tech.patch(unmounted_url, {'position': 5}).status_code == 400
        assert_placement(unmounted_url, rack['id'], None, None)

        mounted = make_device(rack['id'], 10).json()
        mounted_url = f"/api/dcim/devices/{mounted['id']}/"
        for invalid_change in ({'position': 12}, {'rack': None}):
            assert tech.patch(mounted_url, invalid_change).status_code == 400
            assert_placement(mounted_url, rack['id'], 10, 'front')
    finally:
        tech.delete(unmounted_url)

def test_API_X_016_move_to_occupied_rejected_and_original_kept(tech, ids, make_rack, make_device):
    rk = make_rack(12); a = make_device(rk['id'], 10).json(); b = make_device(rk['id'], 4).json()
    assert tech.patch(f"/api/dcim/devices/{b['id']}/", {'position': 10}).status_code == 400
    assert float(tech.get(f"/api/dcim/devices/{b['id']}/").json()['position']) == 4

# ---- permissions (BR-4, FR-14): auditor = view only, technician = change
def test_API_X_017_auditor_can_read_but_not_write(auditor, tech, ids, make_rack, make_device):
    rk = make_rack(12); d = make_device(rk['id'], 10).json()
    assert auditor.get(f"/api/dcim/racks/{rk['id']}/").status_code == 200
    assert auditor.get(f"/api/dcim/devices/{d['id']}/").status_code == 200
    assert auditor.post('/api/dcim/racks/', dict(name=uniq('rk'), site=ids['site'], u_height=12)).status_code == 403
    assert auditor.post('/api/dcim/devices/', body(ids, rk['id'], 1, 'front')).status_code == 403
    assert auditor.patch(f"/api/dcim/racks/{rk['id']}/", {'u_height': 20}).status_code == 403
    assert auditor.patch(f"/api/dcim/devices/{d['id']}/", {'position': 1}).status_code == 403
    assert auditor.delete(f"/api/dcim/racks/{rk['id']}/").status_code == 403
    assert rack_of(tech, rk['id'])['u_height'] == 12 and len(devices_in(tech, rk['id'])) == 1   # nothing changed

def test_API_X_018_missing_or_invalid_token_denied(ids):
    h = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    r = requests.post(BASE + '/api/dcim/racks/', headers=h, json=dict(name=uniq('rk'), site=ids['site'], u_height=12))
    assert r.status_code in (401, 403)
    bad = dict(h, Authorization='Token ' + 'x' * 40)
    assert requests.get(BASE + '/api/dcim/racks/', headers=bad).status_code in (401, 403)

def test_API_X_019_unknown_rack_is_404(tech): assert tech.get('/api/dcim/racks/99999999/').status_code == 404
