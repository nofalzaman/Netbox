# 03 - Test plan, estimation, risks, exit criteria
## Test plan
Scope: WF1/WF2 (see 01). Approach by risk: High (score >=15) -> MCC + MC/DC, full EP/3-pt BVA, mutation, security & perf checks; Medium (8-14) -> EP + BVA + decision/state tables; Low (<8) -> smoke and use-case alternatives only.
Roles: Nofal (24I-3117) - unit/whitebox, mutation, CI, OpenAPI + generator, and shared test management; Aoun (24I-3065) - SonarQube and CFG comparison, API test execution, browser use cases, usability/accessibility, defensive security, performance/recovery, defect log/RCA, and weekly reports. Each student owns two use cases for the viva and commits their own contributions. Confirm the individual use-case assignments before final submission.
Environment: Ubuntu, Python 3.12, PostgreSQL 16, Redis, NetBox runserver 127.0.0.1:8000, Playwright+Chromium, k6, SonarQube, ZAP. Data: synthetic via scripts/seed.py; reset via scripts/reset_db.sh.
Entry: baseline runs, seed OK, accounts work. Exit: see below. Suspension: baseline will not start / DB corrupt / >30% tests blocked. Resumption: environment restored and reseeded.
Schedule: set by Aoun/Nofal against the deadline (to fill with your actual dates).

## Three-point estimates (hours; PERT E=(O+4M+P)/6)
| Area | O | M | P | E | Actual (fill at end) |
|---|---|---|---|---|---|
| Setup/baseline/docs | 3 | 5 | 9 | 5.3 | |
| Static analysis + CC hand calc | 2 | 4 | 7 | 4.2 | |
| Unit/whitebox + MCC/MC/DC | 8 | 14 | 22 | 14.3 | |
| OpenAPI + generator | 4 | 7 | 12 | 7.3 | |
| API/integration tests | 6 | 10 | 16 | 10.3 | |
| Mutation + CI gate | 5 | 9 | 15 | 9.3 | |
| Browser use cases | 6 | 10 | 16 | 10.3 | |
| Usability/accessibility | 3 | 5 | 8 | 5.2 | |
| Security | 3 | 5 | 8 | 5.2 | |
| Performance + recovery | 4 | 6 | 10 | 6.3 | |
| Defects/RCA/reporting | 4 | 7 | 11 | 7.2 | |

## Risk register (L x I, 1-5)
| ID | Type | Risk | L | I | Score | Level | Technique / depth |
|---|---|---|---|---|---|---|---|
| R1 | Product | Overlap check wrongly accepts conflicting rack positions (BR-2) | 3 | 5 | 15 | High | MCC, MC/DC, decision table, mutation |
| R2 | Product | Height boundary (BR-1) off-by-one allows 0 or 101U racks | 2 | 4 | 8 | Med | 3-pt BVA, mutation |
| R3 | Product | Rack shrink orphans mounted devices (FR-13) | 3 | 4 | 12 | Med | State transition, API integration |
| R4 | Product | View-only user can modify data (BR-4) | 2 | 5 | 10 | Med | Access matrix, Playwright |
| R5 | Product | Rejected request partially changes state (non-atomic) | 2 | 5 | 10 | Med | Read-back after rejection, recovery test |
| R6 | Product | Duplicate rack names when location null (W1) | 4 | 3 | 12 | Med | EP, defect log |
| R7 | Product | Retry/repeated POST creates duplicates | 3 | 4 | 12 | Med | Repeated-request tests |
| R8 | Product | Inaccessible form (labels, keyboard) | 3 | 3 | 9 | Med | Lighthouse + axe |
| R9 | Product | Slow placement validation at load (get_available_units per request) | 3 | 4 | 12 | Med | k6 p95 |
| R10 | Product | Vulnerable dependency or weak cookie flags | 3 | 4 | 12 | Med | pip-audit, ZAP passive |
| P1 | Project | Two-person team, large codebase, time pressure | 4 | 4 | 16 | High | Scope-limited to placement logic; weekly review |
| P2 | Project | Tool/env limits (SonarQube, ZAP heavy on laptops) | 3 | 3 | 9 | Med | Run on stronger machine; Docker |

## Exit criteria (measurable)
| ID | Type | Criterion | Linked risks |
|---|---|---|---|
| EC-1 | Functional | 100% of FR-01..14 covered; 100% of tests for R1/R3/R5 pass; 0 open Critical/High defects | R1,R3,R5 |
| EC-2 | Quality | 100% statement+branch on in-scope business-rule module; mutation score >= 80% (threshold to justify with data) | R1,R2 |
| EC-3 | Security | Access matrix 4/4+ checks match; 0 unaddressed High dependency findings | R4,R10 |
| EC-4 | Performance | POST /api/dcim/devices/ p95 <= 500 ms at 5 VUs and failures < 1% | R9 |
