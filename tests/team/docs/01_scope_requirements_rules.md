# 01 - System, Scope, Requirements, Business Rules, Test Basis
Project: SE3002 Final - NetBox DCIM (rack + device placement). Baseline 7d897955c5a3185bae6e33a8fa47f5fe2e2375fe (4.7.5-50, Apache-2.0).
Members: Nofal (24I-3117), Aoun (24I-3065).

## 1. Scope
Module: DCIM (`dcim` app). Surfaces: browser UI (/dcim/racks/, /dcim/devices/) and REST API (/api/dcim/racks/, /api/dcim/devices/). Storage: PostgreSQL.
| | WF1 Create rack | WF2 Place device in rack |
|---|---|---|
| Starting condition | Site "SQE Test Site" exists; no rack with the new name | Rack exists (12U, empty); Server-2U device type (u_height=2) and role exist |
| User action | Technician submits name, site, u_height=12, status=active | Technician submits device with rack, position p, face=front |
| Expected outcome | Rack saved (201); device_count=0; visible in UI/list | p=10 -> 201 occupying U10-U11; p=12 -> 400; rejected request leaves existing placement unchanged |
**Shared record:** rack (its `u_height` + unit occupancy). WF1 creates/sets it; WF2 reads it to validate and changes occupancy; resizing the rack (WF1 field) is in turn constrained by WF2 devices.
Out of scope: virtual chassis, child devices, cables, GraphQL, plugins, SSO/LDAP.

## 2. Functional requirements (14; >=3 per workflow)
| ID | WF | Requirement | Basis |
|---|---|---|---|
| FR-01 | 1 | Technician can create a rack with name, site, u_height, status; response 201 and record persisted | Docs: Rack model; observed |
| FR-02 | 1 | u_height outside 1..100 is rejected with 400 and no rack created | Source: `RACK_U_HEIGHT_MAX=100`, MinValueValidator(1) |
| FR-03 | 1 | Missing required field (name, site) rejected with field-specific 400 | DRF/model; to verify |
| FR-04 | 1 | New rack can be read back (API + UI) with u_height as set and 0 devices | Observed |
| FR-05 | 1 | Non-numeric / non-integer u_height rejected | DRF PositiveSmallInteger |
| FR-06 | 1 | Rack name unique within a Location (assumption A1, see section 5) | Source: UniqueConstraint(location,name) |
| FR-07 | 2 | Technician can mount a device at a free position with a face; 201, position stored | Observed |
| FR-08 | 2 | Position overlapping an occupied unit is rejected (400) and stored data unchanged | Source: `get_available_units`; observed |
| FR-09 | 2 | Device that would extend above the rack top is rejected (e.g. 2U at U12 in 12U rack) | Observed |
| FR-10 | 2 | Position requires a face; position requires a rack | Source: Device.clean |
| FR-11 | 2 | Position must be a multiple of 0.5 U (API accepts 1 decimal place only) | Source + observed |
| FR-12 | 2 | Unmounting (position=null) or moving a device frees/reassigns its units | Source: `exclude` list |
| FR-13 | 1+2 | Rack u_height cannot be reduced below the top of any mounted device | Source: Rack.clean; observed |
| FR-14 | 1+2 | Auditor (view only) cannot create racks or devices (403); technician can | Observed |

## 3. Business rules (>=4; required types covered)
| ID | Type | Rule |
|---|---|---|
| BR-1 | **Boundary / limit** | Rack u_height is an integer 1 <= h <= 100. |
| BR-2 | **Decision (>=2 Boolean conditions)** | A device is accepted at a position iff C1 rack face given AND C2 device fits inside rack (p>=start, p+h-0.5 <= top) AND C3 all required units free. Full-depth device types block both faces; non-full-depth block only their face. |
| BR-3 | **State change** | Device placement states: Unracked -> Racked(no position) -> Mounted. Position/face require a rack; mounting needs valid BR-2; unmounting always allowed; rack shrink blocked while a mounted device would stick out (FR-13). |
| BR-4 | Authorization | Only users holding add/change/delete object permissions may modify racks/devices; view-only users get 403. |
| BR-5 | Boundary (granularity) | Position in 0.5 U steps, model minimum 1 (so 0.5 is rejected), max 1 decimal; effective max = rack height - device height + 1. |
| BR-6 | Uniqueness | (location, rack name) unique. |

## 4. Roles and access matrix (expected)
| Action | technician | auditor | sqe_admin |
|---|---|---|---|
| List/read racks & devices | Allow | Allow | Allow |
| Create rack | Allow | **Deny (403)** | Allow |
| Create/mount device | Allow | **Deny (403)** | Allow |
| Change rack u_height | Allow | Deny | Allow |
| Delete rack | Allow | Deny | Allow |
| Create user / token via API | Deny | Deny | Allow |

## 5. Test basis, assumptions and observed behaviour
Sources: NetBox docs (rack, device models), `dcim/models/racks.py`, `dcim/models/devices.py` (Device.clean), live probe (`scripts/probe_baseline.py`).
- A1 (assumption): documentation says names are unique per location; with `location=null` observed behaviour **allows duplicate rack names at the same site** (two racks "P-h12" created, both 201). Treated as potential weakness W1 and requirement FR-06 tested for the location case, with W1 reported.
- A2: Server-2U type is full depth (default), so front/rear face does not change collisions (observed: a 2U at U11 rear blocked U10 front).
- Observed weakness W2: inconsistent validation messages for position 0.5 (">= 1" together with an occupancy message) vs position 0 (">= 0.5"). To be re-verified in Phase 4 and logged as a defect if reproducible.
- Smoke results: start 10 -> 201; same rack starts 11, 12 -> 400 "already occupied or does not have sufficient space".
- Observed boundaries: u_height 0 -> 400, 1/2/12/99/100 -> 201, 101 -> 400. Auditor create rack/device/delete -> 403.

## 6. Decision table - BR-2 (C1 face, C2 fits in rack, C3 units free)
| Rule | C1 | C2 | C3 | Expected |
|---|---|---|---|---|
| 1 | T | T | T | 201 mounted |
| 2 | T | T | F | 400 position occupied |
| 3 | T | F | T | 400 insufficient space |
| 4 | T | F | F | 400 |
| 5 | F | T | T | 400 face required |
| 6 | F | T | F | 400 face required |
| 7 | F | F | T | 400 |
| 8 | F | F | F | 400 |
Auth decision table (BR-4): permission(T/F) x authenticated(T/F): T,T -> 201; F,T -> 403; *,F -> 403 (token missing/invalid; 401/403 to confirm).

## 7. State transition model (device placement)
States: S0 Unracked, S1 Racked-unpositioned, S2 Mounted.
Allowed: S0->S1 (set rack), S0->S2 (rack+position+face valid), S1->S0 (clear rack), S1->S2, S2->S1 (clear position/face), S2->S0 (rack=null,position=null,face=null), S2->S2 (move to free position).
Disallowed (each state at least one): S0: position without rack -> 400; S1: position without face -> 400; S2: position to occupied/out-of-range -> 400; S2: rack=null while position kept -> 400.

## 8. BVA / EP summary (inputs)
| Input | Valid classes | Invalid classes | BVA (below/at/above) |
|---|---|---|---|
| u_height | int 1..100 | <1, >100, non-integer, string, null | 0,1,2 ; 99,100,101 |
| position (12U rack, 2U dev) | 1..11 in 0.5 steps | 0, 12, 13, 1.25, negative, string, null w/ face | 0.5/1/1.5 ; 10.5/11/11.5 (top edge: 11 fits; 11.5 and 12 expected rejected - verify in Phase 4) |
| face | front, rear | other string, missing | n/a |
| rack name | 1..100 chars | empty, >100, duplicate in location | 0,1,2 ; 99,100,101 chars |
| device name | optional, 0..64 chars | >64, null accepted | 63,64,65 chars |
| status | active, planned, ... | unknown value | n/a |
