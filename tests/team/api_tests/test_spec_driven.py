"""EP + 3-point BVA tests driven entirely by generator output (generated/*.json). One invalid value per test."""
import pytest
import yaml, pathlib
from conftest import load_cases, uniq

KNOWN = yaml.safe_load(open(pathlib.Path(__file__).parent / 'known_issues.yaml'))

def mark_known(op, case, request):
    for k in KNOWN:
        if k['op'] == op and k['field'] == case['field'] and k['label'] == case['label']:
            request.applymarker(pytest.mark.xfail(strict=True, reason=f"{k['defect']}: {k['note']}"))

def fix_unique(case, body):
    f = case.get('field')
    if case.get('unique') or f in ('name',):
        v = body.get('name')
        if isinstance(v, str) and v:
            tag = uniq('')[1:7] if len(v) > 8 else None
            body['name'] = (v[:-6] + tag) if tag else v + ''  # keep exact length for BVA
    elif 'name' in body and isinstance(body['name'], str):
        body['name'] = uniq('base')
    return body

_, RACK = load_cases('createRack')
_, DEV = load_cases('createDevice')

@pytest.mark.parametrize('case', RACK)
def test_create_rack(case, tech, ids, request):
    mark_known('createRack', case, request)
    body = dict(case['body']); body = fix_unique(case, body)
    if body.get('site') == 1: body['site'] = ids['site']
    r = tech.post('/api/dcim/racks/', body)
    try:
        want = 201 if case['expect'] == 'accept' else 400
        assert r.status_code == want, f"{case['field']}={case['value']!r} expected {want}: {r.text[:200]}"
        if case['label'] == 'invalid-missing-required':
            errors = r.json()
            assert errors.get(case['field']), errors
        if want == 201:  # read back persisted value
            rid = r.json()['id']; got = tech.get(f'/api/dcim/racks/{rid}/').json()
            if 'u_height' in body: assert got['u_height'] == body['u_height']
    finally:
        if r.status_code == 201: tech.delete(f"/api/dcim/racks/{r.json()['id']}/")

@pytest.mark.parametrize('case', DEV)
def test_create_device(case, tech, ids, make_rack, request):
    mark_known('createDevice', case, request)
    rack = make_rack(12)
    body = dict(case['body']); body = fix_unique(case, body)
    for k, ref in (('site', 'site'), ('role', 'role'), ('device_type', 'device_type_2u')):
        if body.get(k) == 1 and k in case['body']: body[k] = ids[ref]
    if body.get('rack') == 1: body['rack'] = rack['id']
    r = tech.post('/api/dcim/devices/', body)
    try:
        want = 201 if case['expect'] == 'accept' else 400
        assert r.status_code == want, f"{case['field']}={case['value']!r} expected {want}: {r.text[:200]}"
        if want == 201 and body.get('position') is not None:
            got = tech.get(f"/api/dcim/devices/{r.json()['id']}/").json()
            assert float(got['position']) == float(body['position'])
    finally:
        if r.status_code == 201: tech.delete(f"/api/dcim/devices/{r.json()['id']}/")
