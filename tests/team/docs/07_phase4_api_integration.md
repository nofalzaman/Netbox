# 07 - API and integration testing (Phase 4)
Suites: `api_tests/test_spec_driven.py` (generated EP/BVA, 2 params x cases) and `api_tests/test_cross_workflow.py` (19 tests, 21 cases incl. parametrised). Run: `scripts/start.sh && python -m pytest`.
Result: **107 passed, 3 expected failures (strict xfail)**.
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
## Not yet covered (later phases)
API coverage criteria report (endpoint/status-code matrix) and load/recovery (Phase 7); GitHub Issues for DEF-001/002 (Aoun).
