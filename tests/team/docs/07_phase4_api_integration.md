# 07 - API and integration testing (Phase 4)
Suites: `api_tests/test_spec_driven.py` (generated EP/BVA, 2 params x cases) and `api_tests/test_cross_workflow.py` (19 tests, 21 cases incl. parametrised). Run: `scripts/start.sh && python -m pytest`.
Fresh Docker-backed run on 28 November 2026: **107 passed, 3 expected failures (strict xfail)**, including the revised state-transition assertions. Original evidence: `../evidence/live-20261128/api.log` and `api-junit.xml`. This independently reproduces the imported Claude count.
## Coverage of the technique list
| Technique | Where |
|---|---|
| EP + 3-point BVA on every input | generated tests for rack (name, site, u_height, status) and device (name, device_type, role, site, rack, position, face, status); top-edge placement 10/11/12 (`API_X_002`) |
| Decision table (BR-2) | rows 1-3 covered by `API_X_002/003/005`, row 5-8 (face missing) by generated cases + UT_DC_FACE; unit level covers all 8 rows |
| State transitions | every allowed transition `API_X_014`; one disallowed transition from each state `API_X_015`, `016` |
| Rule rejections + read-back | `API_X_003`, `011`, `015`, `016` read the shared rack/device back after rejection and assert nothing changed |
| Repeated requests (no duplicates) | `API_X_007` (same POST twice), `API_X_008` (PATCH twice), `API_X_009/010` (duplicate rack) |
| Permissions | `API_X_017` (auditor read vs write on rack and device), `API_X_018` (no/invalid token) |
| Cross-workflow shared record | `API_X_001` (rack create -> place -> rack device_count + elevation), `011/012` (resize vs placed device) |
## Endpoint weaknesses found
| ID | Weakness | Severity | Risk | Status |
|---|---|---|---|---|
| DEF-001 | Integer sent as `name` is coerced to a string and saved (rack and device) instead of 400 | Low | R5 | known, strict xfail |
| DEF-002 | Two racks with identical name accepted at one site when no location is given (uniqueness only per location) | Medium | R6 | known, strict xfail (`API_X_010`) |
Root cause hypothesis DEF-002: `UniqueConstraint(location, name)` treats NULL locations as distinct in PostgreSQL; fix = `nulls_distinct=False` or a site-scoped constraint. These two will feed the RCA (5 Whys + fishbone) in the defect phase.
## Endpoint and status coverage

These are assertions in the current suite. Record observed results with the next live run.

| Method and route | Asserted status or response content | Cases |
|---|---|---|
| POST `/api/dcim/racks/` | 201, 400, 403, 401 or 403 without credentials | createRack generated cases, API_X_009/010/017/018 |
| GET `/api/dcim/racks/` | 401 or 403 with invalid credentials | API_X_018 |
| GET `/api/dcim/racks/{id}/` | 200, 404 | API_X_017/019 |
| PATCH `/api/dcim/racks/{id}/` | 200, 400, 403 | API_X_011/012/013/017 |
| DELETE `/api/dcim/racks/{id}/` | 403 | API_X_017 |
| GET `/api/dcim/racks/{id}/elevation/` | Occupied and free units | API_X_001 |
| POST `/api/dcim/devices/` | 201, 400, 403 | createDevice generated cases, API_X_002/003/005/007/014/015/017 |
| GET `/api/dcim/devices/` | Filtered placements and counts | API_X_002/003/004/007 |
| GET `/api/dcim/devices/{id}/` | 200 and persisted placement | API_X_015/017 |
| PATCH `/api/dcim/devices/{id}/` | 200, 400, 403 | API_X_008/014/015/016/017 |
| DELETE `/api/dcim/devices/{id}/` | 204 | API_X_006 |

API_X_015 enters each source state before attempting its disallowed transition and checks persisted rack, position and face after each rejection. Phase 7 recovery separately covers HTTP 500 during a controlled Redis outage, 201 on retry and 400 on repeat.
