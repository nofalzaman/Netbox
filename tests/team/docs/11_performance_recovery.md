# 11 - Performance and recovery (Phase 7)

Fresh team-machine run, 28 November 2026: all four benchmarks completed at the original protocol limits. 1 VU p95 **268/250 ms** passed; 5 VUs p95 **1,256/1,296 ms** failed the 1,000 ms limit. Unexpected failures were 0% throughout; runner exit 99. The environment used Docker Desktop, 16 visible CPUs, PostgreSQL 15.20 and Django `runserver --insecure` with a Windows bind-mounted checkout. See `../evidence/live-20261128/performance/` for the summary, original raw samples, environment and exit statuses. The older results below remain historical evidence, not this new measurement.

Verified recovery also passed: Redis shutdown was confirmed unreachable before the write; outage returned 500/HTML, restored health succeeded, retry returned 201, repeat returned 400 and the persisted count stayed one. The initial service-wrapper attempt did not stop Redis and is retained as invalid fault injection. See `../evidence/live-20261128/recovery.log` and its JUnit XML.
## 1. Operation and limits (fixed BEFORE the runs)
Operation: `POST /api/dcim/devices/` - the WF2 placement (state-changing, runs the BR-2 occupancy check that loads every device in the rack). Workload per virtual user (VU): place one valid 2U device at U1 in the VU's own rack, then delete it (cleanup request is tagged separately and excluded from the measurement).
| Workload | p95 limit | Unexpected failures | Why |
|---|---|---|---|
| 1 VU | <= 500 ms | < 1% | Placement is an interactive technician action; ~0.5 s keeps the form feeling immediate. A single user has no queueing, so the tightest limit applies. |
| 5 VUs concurrent | <= 1000 ms | < 1% | Five technicians working at once may queue on a shared database; 1 s is the usual limit for keeping the user's flow of thought. Doubling the 1-VU limit allows for queueing, not for a slowdown without bound. |
"Unexpected failure" = anything other than HTTP 201 for a valid placement into an empty rack. Every request is valid by construction, so even one rejection means a functional or capacity problem; 1% is only a tolerance for transient errors.
## 2. Method
k6 v2.4.0 (OSS). Each run: 10 s warm-up to reach the VU count, then **60 s measured** at a constant VU count (two scenarios, separate racks per scenario). Runs: 1 VU x 2, 5 VUs x 2, same build, machine and starting data (seeded database; every run creates and deletes its own racks). Script `perf/place_device.js`, runner `perf/run_perf.sh`, summariser `perf/summarize.py`. Raw output `perf/results/run_*.raw.json.gz`, summaries `run_*.summary.json`, console logs `run_*.log`, machine details `environment.txt`.
Environment (sandbox, NOT the group's own machine): 1 CPU, 4 GB RAM, Linux 6.18, Python 3.12.3, NetBox at the group's commit, Django `runserver` (development server, single process) with PostgreSQL 16 and Redis on the same machine, k6 on the same machine as the system under test.
## 3. Results vs limits
| Run | VUs | p95 (ms) | limit (ms) | requests/s | unexpected failures | verdict |
|---|---|---|---|---|---|---|
| run_1vu_1 | 1 | 585 | 500 | 1.9 | 0.00% | FAIL |
| run_1vu_2 | 1 | 601 | 500 | 1.9 | 0.00% | FAIL |
| run_5vu_1 | 5 | 1226 | 1000 | 2.2 | 0.00% | FAIL |
| run_5vu_2 | 5 | 1176 | 1000 | 2.2 | 0.00% | FAIL |
Reading: p95 is the response time within which 95% of the measured requests finished; "requests/s" is completed placement requests per second in the 60 s window.
## 4. Interpretation
- **Zero unexpected failures in all four runs** (functional behaviour holds under concurrency: no duplicate or conflicting placements).
- **The response-time limits were NOT met in this environment**: 1 VU p95 585/601 ms vs 500; 5 VUs p95 1226/1176 ms vs 1000. The limits were not changed after seeing the results.
- Throughput rose only from 1.9 to 2.2 requests/s when going from 1 to 5 users while p95 doubled: the server is saturated by a single user's requests (one CPU shared by k6, the dev server, PostgreSQL and Redis), so extra users only queue. This points at the environment (single-process dev server on one core), not at a defect in NetBox's placement logic; it is a hypothesis, not proven.
- Both pairs of runs agree within ~3% (585/601, 1226/1176), so the measurement is repeatable.
- **Required follow-up (Aoun, own machine):** repeat with k6 and the application on a machine with several cores, and preferably gunicorn instead of `runserver` (gunicorn 26.2 is already installed with NetBox's requirements). If p95 is then within the limits the finding is environmental; if not, profile `Rack.get_available_units` (it loads and walks every device in the rack on each placement).
- Run log for integrity: attempt 1 was discarded (warm-up and measured scenarios shared a rack so the first measured placements collided with HTTP 400; fixed), attempt 2 produced no data (server not running, k6 setup exit 107); attempt 3 is the one reported. The discarded data is kept in `perf/results_discarded_run1/`.
## 5. Failure and recovery test (`recovery/test_recovery.py`, 1 test, passes)
Fault injection: the Redis dependency is stopped (`service redis-server stop`) before the placement is sent; configurable with `RECOVERY_STOP_CMD` / `RECOVERY_START_CMD` (needs root or an equivalent, e.g. `docker stop`).
| Step | Observation |
|---|---|
| 1 outage, write sent | HTTP **500**, body is an HTML page (`Content-Type: text/html`) |
| 2 persisted state during outage (queried directly in PostgreSQL) | 0 rows for the device name - the failed write left **no partial record** |
| 3 dependency restored | API healthy again after the service start (polled `/api/status/`), still 0 rows |
| 4 same request retried | HTTP 201; exactly 1 row; rack, position 10 and face front correct |
| 5 same request repeated | HTTP 400 (position occupied); still exactly 1 row - **no duplicate** |
Also observed: while Redis is down every API request (reads too) returns 500, so Redis is a single point of failure for the whole application.
## 6. Findings
| ID | Finding | Severity | Risk | Root cause / recommendation |
|---|---|---|---|---|
| PERF-1 | p95 above the pre-set limits for placement in the sandbox (585-601 ms at 1 VU, 1176-1226 ms at 5 VUs); 0% failures | Medium (until re-measured on the target machine) | R9 | Single-core, single-process environment; saturation visible (throughput flat). Re-run on target hardware; if still above, profile occupancy check |
| DEF-003 | During a dependency outage the REST API answers with an HTML error page (HTTP 500, `text/html`) instead of a JSON error, breaking API clients that parse JSON | Low | R5 | The failure happens before the view/serializer layer so the API error handler is not used; fix: return a JSON 500/503 for `/api/` paths in middleware |
| OBS-1 | Redis outage makes the whole API unavailable (reads and writes) | Informational | R9 | Architectural dependency; document and monitor Redis |
Recovery verdict: atomic failure, clean recovery, idempotent retry - the property the brief asks to verify holds.
## 7. Manual steps
1. Run `K6=k6 START_NETBOX=1 perf/run_perf.sh` from `tests/team/`. With NetBox already running, omit `START_NETBOX=1` and set `PERF_SERVER_DESCRIPTION` to describe the actual server and services. Keep the fresh directory printed by the runner, including its `environment.txt`.
2. Compare with the same limits, record the numbers in the report next to the sandbox numbers, and keep both.
3. Run `python -m pytest recovery -s` (root needed for the default stop command) and screenshot the output.
