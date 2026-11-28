# 06 - White-box unit testing: scope, coverage, MCC and MC/DC (Phase 4)
Tests: `unit/test_placement_rules.py` (67 Django TestCase tests against the real NetBox models + PostgreSQL). Run: `scripts/unit_coverage.sh`.
## Critical business-rule module (scope)
`dcim/models/racks.py`: `Rack.units`, `Rack.get_available_units`, `Rack.clean` (height/start-unit state rule, BR-1/BR-3). `dcim/models/devices.py`: `Device.clean` lines 843-931 (site/location/rack/face/position/space checks, BR-2/BR-5). Rest of NetBox (IPs, virtual chassis, UI) is out of scope; a whole-repo 100% is not realistic for a 2-person team.
## Coverage result (coverage.py, statement + branch, in-scope functions only)
| Function | Statements covered | Uncovered |
|---|---|---|
| Rack.units | 4/4 | - |
| Rack.get_available_units | 19/19 | - |
| Rack.clean | 23/24 | line 471 (see U1) |
| Device.clean (843-931) | 32/33 | line 905 (see U2) |
Total 78/80 statements (97.5%); both gaps are provably unreachable.
**U1 `racks.py:471`** (`location.site != site` inner check): the earlier check `site_id and location_id and location.site_id != site_id` raises first for any mismatch, and `site` is non-null, so the inner raise can never run (dead/defensive code). Branch (470->471) is the same gap.
**U2 `devices.py:905`** (child device with position): a position requires a face (checked earlier), a child device with a face is rejected on the previous check, and child types are 0U so the 0U check also fires first. Unreachable through validated input. `test_UT_DC_CHILD_position_rejected` documents this (it is rejected by an earlier rule).
Decision: report as justified uncovered code; optionally propose upstream removal as a code-quality finding (SonarQube may flag it).
## MCC and MC/DC tables
Notation T/F per condition, short-circuit order as in the code. `*` = not evaluated.
### D1 `get_available_units` blocking test: A or B or C (A: rack_face is None, B: d.face == rack_face, C: device is full depth) - complete MCC = 8 rows, all tested
| Row | A B C | Blocks units? | Test |
|---|---|---|---|
| 1 | T T T | Y | UT_AU_MCC_TTT |
| 2 | T T F | Y | UT_AU_MCC_TTF (needs face=None data, only via unvalidated DB rows) |
| 3 | T F T | Y | UT_AU_MCDC_TFT_and_FTT |
| 4 | T F F | Y | UT_AU_MCDC_TFF |
| 5 | F T T | Y | UT_AU_MCDC_TFT_and_FTT |
| 6 | F T F | Y | UT_AU_MCDC_FTF |
| 7 | F F T | Y | UT_AU_MCDC_FFT |
| 8 | F F F | N | UT_AU_MCDC_FFF |
MC/DC pairs (n+1 = 4 tests): A: rows 4 vs 8; B: rows 6 vs 8; C: rows 7 vs 8.
### D2 `Rack.clean` location rule: a (site_id) and b (location_id) and c (location.site_id != site_id)
| a b c | Outcome | Test |
|---|---|---|
| T T T | reject | UT_RC_LOC_TTT |
| T T F | ok | UT_RC_LOC_TTF |
| T F * | ok | UT_RC_LOC_TFx |
| F * * | ok | UT_RC_LOC_FTx |
MC/DC: a: (F,T,T)->(T,T,T) rows 4 vs 1; b: rows 3 vs 1; c: rows 2 vs 1 (4 tests).
### D3 two-condition rules (any(dims) and not unit; max_weight and not weight_unit; position and ...)
Each has rows TT (reject), TF (ok), F* (ok) = full MCC and MC/DC (3 tests): `UT_RC_DIM_*`, `UT_RC_WT_*`, `UT_DC_HALF_*` (position%0.5), `UT_DC_FACE_*` (position and not face), `UT_DC_0U_*` (position and u_height==0), and space rule `position and position not in available` = `UT_DC_FIT_overlap` / `FIT_boundary_12` (TT reject), `FIT_boundary_10/11` (TF ok), `FIT_rack_without_position_skips_check` (F).
### D4 `Device.clean`: rack and location and rack.location != location
TTT reject `UT_DC_RACKLOC_rack_location_mismatch`; TTF ok `..._match_ok`; TF* ok `..._rack_without_device_location_ok`; F** ok `..._FTx_no_rack_with_location_ok`. MC/DC 4 tests.
### D5 `Device.clean`: rack and site != rack.site
TT reject `UT_DC_RACKSITE_TT`; TF ok `UT_DC_01_valid_mount_front`; F* ok `UT_DC_02_unracked_ok`.
## Business-rule coverage (all four required rules)
BR-1 height boundary (Rack.clean shrink tests SHRINK_*, API BVA); BR-2 placement decision (D1, D3 space rule, FIT_* tests incl. 10/11/12 boundary); BR-3 state change (SHRINK_*, START_*, RT_*, NORACK_*, CHILD_*); BR-4 authorization is outside model code - covered at API level (`test_API_X_017/018`).
