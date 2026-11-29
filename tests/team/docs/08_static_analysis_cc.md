# 08 - Static analysis, metrics and cyclomatic complexity (Phase 5)
## 1. Tool results available without SonarQube (radon 6.0.1, run in the sandbox on baseline 7d89795)
| Metric | Value | What it shows |
|---|---|---|
| Blocks analysed in `dcim/models` | 388 | scope of the complexity scan |
| Average cyclomatic complexity | 4.72 (rank A) | most functions are simple, risk is concentrated in a few |
| `Device.clean` | **59 (rank F)** | single method holds the whole validation of a device (site/location/rack/face/position/space/VC/IP); very hard to test exhaustively - drives risk R1 |
| `Rack.clean` | 19 (C) | height/start-unit/location/dimension rules (BR-1, BR-3) |
| `Rack.get_available_units` | 11 (C) | placement decision BR-2 (compound `or` of 3 conditions) |
| `Rack.units` | 2 (A) | unit numbering |
| Maintainability index | racks.py 33.5 (A), devices.py 3.7 (C) | devices.py is a large (1538 LOC) module with low maintainability |
| LOC / SLOC | racks.py 810/594, devices.py 1538/1268 | size of the code under test |
Interpretation: complexity is concentrated in `Device.clean`; it justifies scoping white-box depth (MCC + MC/DC) to its placement block and `get_available_units`, and the exit criterion on mutation score.

## 2. Hand-calculated cyclomatic complexity - `Rack.get_available_units` (racks.py:573)
Method: V(G) = P + 1 where P = number of predicate (decision) nodes in the control-flow graph, with short-circuit `or` conditions counted as separate predicates; cross-check with V(G) = E - N + 2.
Predicate nodes (in order):
| # | Predicate | Source |
|---|---|---|
| 1 | `if ignore_excluded_devices` | line 585 |
| 2 | `if exclude is not None` | 588 |
| 3 | `for d in devices` | 594 |
| 4 | `rack_face is None` (A) | 595 |
| 5 | `d.face == rack_face` (B) | 595 |
| 6 | `d.device_type.is_full_depth` (C) | 595 |
| 7 | `for u in drange(...)` | 596 |
| 8 | `except ValueError` (try/except branch) | 599 |
| 9 | `for u in units` | 606 |
| 10 | `if set(...).issubset(units)` | 607 |
P = 10, **V(G) = 10 + 1 = 11**.
CFG check (nodes N, edges E): entry; 10 predicate nodes (condition 4-6 share the `if` but are separate nodes); statements collapsed into basic blocks: init (devices query + units), remove-body, try body, except body, append, return = 6 blocks; plus exit. N = 1 + 10 + 6 + 1 = 18 (with merge nodes folded in); E = 27 -> E - N + 2 = 11. (Draw the CFG in the report; the count of 10 predicates is the checkable part for the viva.)
Comparison: **radon = 11, hand = 11**. SonarQube (Python cyclomatic) counts +1 per function, `if`, `for`, `except`, and each boolean operator (`and`/`or`) -> 1 + 1 + 1 + 1 + 1 (the `if` on 595) + 2 (`or`,`or`) + 1 + 1 + 1 + 1 = **11** expected; **fill in the actual SonarQube value** after the scan and note any difference (Sonar's *cognitive* complexity differs: it penalises nesting, expect a higher number, e.g. nested `for`/`if`/`try` add nesting increments).
Why the MCC/MC-DC test count follows from it: 4 MC/DC tests for the 3-condition decision (docs/06) versus 8 for complete MCC.

## 3. SonarQube run (to be executed on a machine with >= 4 GB free RAM) 
1. `docker compose -f tests/team/static/docker-compose.sonar.yml up -d` (Linux: `sudo sysctl -w vm.max_map_count=262144`), open http://localhost:9000 (admin/admin, change password), create project `sqe-netbox-dcim`, generate a token.
2. `SONAR_TOKEN=<token> tests/team/static/run_sonar.sh` (runs unit tests with coverage and the scanner).
3. Record in the report, for `netbox/dcim` and for the business-rule files: Lines of code, Cyclomatic + Cognitive complexity, Duplications %, Code smells, Bugs, Vulnerabilities, Security hotspots, Coverage %, Technical debt, Reliability / Security / Maintainability ratings. For each, one sentence on what it shows. Expected talking points: Device.clean complexity; low coverage of whole `dcim` (because only the placement module is tested - say so honestly); duplication in model code.
4. Screenshot the dashboard (evidence) - **manual step for Aoun/Nofal**.

## Saved local SonarQube results

The verified local project is `sqe-netbox-dcim`. The saved gate returned **OK**, with zero new violations against a maximum of zero. GitHub Actions verification is pending.

| Metric | Saved value | Interpretation |
|---|---:|---|
| Coverage | 3.8% | Uses the full scanned DCIM scope. The scoped business-rule coverage gate passed separately. |
| Cyclomatic complexity | 2,737 | Aggregate across the scanned scope. The Radon and manual function-level value for `Rack.get_available_units` is 11. The saved Sonar export has no function-level measurement. |
| Cognitive complexity | 2,923 | Aggregate measure of control-flow understandability in the scanned scope. |
| Bugs / code smells | 0 / 0 | Counts recorded by the scan profile. |
| Vulnerabilities / security hotspots | 1 / 0 | One reported vulnerability remains to be reviewed by the SonarQube owner. |

Keep the [metrics export](../evidence/live-20261128/sonar-metrics.json) and [quality-gate response](../evidence/live-20261128/sonar-quality-gate.json). Aoun owns the dashboard screenshot and finding triage.
