# Test completion and defect analysis

Review date: 28 November 2026. Repository: [nofalzaman/Netbox](https://github.com/nofalzaman/Netbox). Application baseline: `7d897955c5a3185bae6e33a8fa47f5fe2e2375fe`.

## Release decision

**Hold.** Both fresh 5-VU runs missed their latency target. The fresh mutation gate passed. The accessibility after-fix scans are saved. GitHub PR checks remain pending. See the [saved live evidence](../evidence/live-20261128/README.md) and [verification tracker](12_verification_and_evidence.md).

| Criterion | Target | Actual and decision |
|---|---|---|
| EC-1 Functional | Cover all 14 requirements, pass all checks for R1/R3/R5 and have no open Critical/High defects | 14/14 requirements have executable references. Local API passed 107 cases with 3 strict expected failures. Chromium passed 47 cases before the rack-label change. Defect triage and the new regression check remain pending. |
| EC-2 Quality | Cover all reachable in-scope statements and branches. CI requires at least 95% of non-equivalent mutants killed and zero surviving non-equivalent custom mutants. | Local coverage gate passed with 77 white-box cases. Local SonarQube gate passed. Fresh mutation completed with 292 of 296 killed (98.65% raw). The four survivors matched the equivalent-mutant register. The local mutation gate passed at 100.0% of non-equivalent mutants against a 95.0% threshold. GitHub gate evidence remains pending. The plan still shows its provisional 80% target. |
| EC-3 Security | Match at least four access decisions and address all High dependency findings | The local Chromium run includes the access matrix. Passive ZAP browser execution passed 20 checks. The Python audit reported one advisory, and the browser-toolchain npm audit reported 10 high and 20 moderate findings. Triage remains pending. |
| EC-4 Performance | Plan: p95 at most 500 ms at 5 VUs and failures below 1%. Benchmark protocol: 500 ms at 1 VU and 1,000 ms at 5 VUs. | At 1 VU, p95 was 268 and 250 ms, both within the benchmark limit. At 5 VUs, p95 was 1,256 and 1,296 ms, both above either 5-VU limit. Unexpected failures were 0% across all four runs. [k6 summaries](../evidence/live-20261128/performance/summary.md) |

## Defect register and Pareto inputs

Priorities and triage below are proposed for student review. GitHub issue IDs and lifecycle dates require actual issue records.

| Record | Category | Severity | Priority | Triage and evidence | Risk |
|---|---|---|---|---|---|
| DEF-001 | Input validation | Low | P3 | Confirm whether strict string-only validation is an API contract, then retain or revise the two strict xfails. [API report](07_phase4_api_integration.md) | R5 |
| DEF-002 | Data integrity | Medium | P2 | Decide whether site-wide uniqueness should apply to racks without a location before changing schema or validation. [API report](07_phase4_api_integration.md) | R6 |
| DEF-003 | Error handling | Low | P3 | Reproduce the HTML outage response and evaluate a structured 5xx response for API clients. [Recovery report](11_performance_recovery.md) | R5 |
| PERF-1 | Performance | Medium | P2 | Repeat on the target environment at the same thresholds before attributing the slowdown to the application. [k6 summaries](../perf/results/) | R9 |

Preliminary Pareto for these four records has one item per category, 25% each and cumulative shares of 25%, 50%, 75% and 100%. Update it from the final triaged register, including only confirmed defects within the declared scope.

## Root cause analysis

### DEF-002 · Duplicate names on racks with no location

Five Whys: two records are saved → the existing duplicate check applies to the location/name combination → the location is optional → the database treats NULL locations as distinct under the current uniqueness constraint → the test basis leaves the intended uniqueness scope for unlocated racks ambiguous. The last link requires a product decision.

Fishbone inputs: **data** optional location; **validation** uniqueness keyed by location/name; **database** NULL semantics; **requirements** unclear site-level uniqueness; **tests** earlier located-rack cases lack the NULL-location case. Corrective action: agree on the scope, then enforce that scope and verify existing data against it. Preventive action: test located/unlocated racks, same/different sites, and persistent state after rejected writes.

### DEF-003 · API outage returns HTML

Five Whys: client receives HTML → the request falls through to a general error response → the exception appears to occur outside normal REST response handling → the Redis dependency is unavailable during request processing → the API has no verified structured fallback for this path. The exception location and fallback behavior need a fresh trace and source corroboration.

Fishbone inputs: **dependency** Redis outage; **application** error handler boundary; **contract** API clients expect JSON; **observability** imported response is available, full traceback pending; **tests** recovery checks atomicity, with response format documented separately. Corrective action: locate the error boundary and add a structured response where appropriate. Preventive action: verify error format, rollback and retry behavior in recovery checks.

## Progress, GQM and deviations

This handoff snapshot is dated 28 November and does not establish prior weekly activity. The plan lacks dated milestones and actual effort. Enter each week's actual hours and control actions against the [plan and estimates](03_test_plan_risk.md).

| Goal | Metric | Current evidence | Control action |
|---|---|---|---|
| Verify requirement coverage | Requirements with executable references ÷ 14 | 14/14 mapped. This is traceability coverage only. | Record the verified pass count after the live run. |
| Compare finding density | Confirmed defects ÷ in-scope KLOC | Pending approved defect inventory and consistent production-code LOC measurement. | Record the source scope and the exact denominator on the baseline commit. |
| Assess fix durability | Reopened defects ÷ closed defects | Pending issue lifecycle data. With zero closed issues, the rate is undefined. | Calculate from GitHub issue history after triage. |

Current deviations: the fresh mutation run completed after several Docker interruptions. The accessibility regression passed. Axe flagged five Rack Add controls under label-title-only before the fix and two after it. Lighthouse accessibility stayed at 93 for Rack Add and 100 for Device Add and Rack Detail. GitHub PR proof is pending. The fresh benchmark ran in the Docker Desktop test environment. Record actual effort beside each PERT estimate.

## Residual risk

| Risks | Residual exposure until the remaining runs |
|---|---|
| R1, R2, R3 | Fresh local unit and API evidence covers the scoped business rules, boundaries and rack shrink. PR gate proof is pending. |
| R4 | Browser role-control evidence is saved. Denial screenshots remain pending. |
| R5, R7 | The saved recovery run confirmed outage, restoration, retry and duplicate prevention. Rerun the latest pre-outage assertion after mutation. |
| R6 | Duplicate unlocated racks remain an open product decision. |
| R8 | The accessibility baseline identified missing labels. The rack-form regression passed. Axe cleared outer width, height and depth. Weight and max weight still have the label-title-only finding. |
| R9 | Both fresh 5-VU measurements exceeded the latency target. |
| R10 | The dependency and passive scan reports are saved. Triage remains pending. |
| P1, P2 | GitHub PR gate setup still affects completion. |

Ownership is recorded in the [test plan](03_test_plan_risk.md). Include the [AI-use record](13_ai_use.md) and original test artifacts with the final PDF.
