# 05 - OpenAPI spec and test-data generator (Phase 3)
Files: `api/openapi.yaml` (spec), `generator/gen.py` (generator), `generated/*.json` (output), `api_tests/` (pytest suite using the output), `scripts/demo_constraint_change.sh`.
## How it works
1. Spec describes POST /api/dcim/racks/ and /api/dcim/devices/ plus GET/PATCH/DELETE. Constraints mirror NetBox source (u_height 1..100, rack name <=100, device name <=64, position multipleOf 0.5, min 1, status/face enums).
   Custom extension keys: `x-example` (valid baseline), `x-unique` (harness randomises the value, preserving length), `x-ref` (foreign key id), `x-effective-maximum` (context limit: position max 11 for a 2U device in a 12U rack), `x-null-expect`.
2. `gen.py` builds a valid baseline body, then for every property emits ONE-field-changed cases: EP classes (valid, below/above, wrong type, null, not-multiple, invalid enum, missing required) and 3-point BVA (min-1/min/min+1, max-1/max/max+1; step = multipleOf or 1; length for strings). Counts: createRack 34 cases (12 BVA), createDevice 55 (9 BVA).
3. `api_tests/test_spec_driven.py` reads `generated/*.json`, posts each case with the technician token, asserts 201/400 and reads back the stored value on success. Cleanup after each case.
## Results (live run, baseline commit)
87 passed, 2 expected failures (strict xfail). Command: `scripts/start.sh && python -m pytest`.
## Findings from running the generated tests
| ID | Finding | Severity | Risk |
|---|---|---|---|
| DEF-001 | Rack and device `name` given as JSON integer 123 are silently coerced to "123" and saved (201) instead of rejected (400). Input type validation weakness. | Low | R5 |
| SPEC-FIX | My first spec wrongly required device `name`; NetBox allows empty/null names. Spec corrected - evidence that the generator + live run validates the spec. | (spec error) | - |
Not covered by generated cases (done in Phase 4): overlap/fit, state transitions, auth, repeated requests, read-back after rejection, rack shrink.
## Viva demo: change two constraints
`scripts/demo_constraint_change.sh` changes u_height 1..100 -> 2..64 and rack name length 1..100 -> 3..50, regenerates, and prints before/after BVA:
u_height: (0,1,2 | 99,100,101) -> (1,2,3 | 63,64,65); name length: (0,1,2 | 99,100,101) -> (2,3,4 | 49,50,51).
Running the suite against the changed spec makes the BVA cases for u_height 65..100 and name 51..100 fail because NetBox still enforces the old limits - demonstrating spec/implementation drift detection.
Viva tip: be ready to edit `openapi.yaml`, run `python generator/gen.py`, and predict which cases flip between accept and reject.
