# Verification and evidence tracker

Handoff checked 28 November 2026. The local checkout and both local remote-tracking refs pointed to `36b503c8658b7c16b060d389b3f6c2f2e351ec86`. The checkout was clean and `netbox/` matched upstream baseline `7d897955c`. GitHub returned no PR-triggered workflow runs or combined commit statuses for the handoff SHA. A direct remote ref check failed because the shell could not resolve GitHub.

Record the commit, tool versions, environment, date, exit status and original artifact path for each run below. Screenshots supplement the raw reports and logs.

## Live continuation: 28 November 2026

This section supersedes the handoff's runtime-access limitation. Docker was unavailable inside the sandbox; an approved outside-sandbox check reached Docker Desktop's Linux engine. Fresh evidence is in [`../evidence/live-20261128/`](../evidence/live-20261128/). Runs use `36b503c8658b7c16b060d389b3f6c2f2e351ec86` plus the existing uncommitted changes and the harness corrections recorded with the evidence. Application source remains at the upstream baseline.

The disposable `sqe-netbox-verification` container uses Python 3.12.16, Django 6.1.3, PostgreSQL 15.20 and Redis 7.0.15, with 16 visible CPUs. This is a Debian container on Docker Desktop/WSL2, rather than the README's Ubuntu/PostgreSQL 16 environment. No other project's services were stopped. The local server requires `runserver --insecure` to serve the collected static assets with DEBUG disabled.

| Fresh check | Result | Original evidence |
|---|---|---|
| Generator and constraint demo | Passed; generated cases match the committed files | `generator.log`, `generator-match.log`, `constraints.log` |
| API | 107 passed, 3 strict expected failures | `api.log`, `api-junit.xml` |
| Whitebox and coverage gate | 77 passed; gate passed; only documented lines 471 and 905 uncovered | `whitebox.log`, `coverage.json`, `coverage.xml`, `coverage-gate.log` |
| Recovery | Passed after verified Redis shutdown: 500 during outage, healthy restore, 201 retry, 400 repeat, one record | `recovery.log`, `recovery-junit.xml` |
| Chromium | 47 passed, zero unexpected/skipped/flaky results | `playwright-final.log`, `playwright-final-report/`, `browser-final-results/results.json` |
| Accessibility baseline | Axe and Lighthouse completed. Lighthouse accessibility: rack-add 93, device-add 100, rack-detail 100. Findings remain open; no after-fix result is claimed. | `browser-final-results/axe_before_*.json`, `browser-results/lh_before_*.json`, `a11y-summary-before.log` |
| Passive ZAP | 20 browser checks passed; passive alerts retained, including missing security headers | `zap-browser.log`, `zap-alerts.json`, `zap-alert-summary.log` |
| Dependency audits | pip-audit: one advisory in social-auth-core 5.2.0; e2e browser-toolchain npm audit: 10 high and 20 moderate findings | `pip-audit.json`, `dependency-audit.log`, `npm-audit.json` |
| SonarQube | Local scan and local quality gate passed; coverage imported (3.8% over the full DCIM scope, distinct from the in-scope business-rule coverage gate). One vulnerability is reported. This does not verify the GitHub SQE quality gate. | `sonar.log`, `sonar-metrics.json`, `sonar-quality-gate.json` |
| Performance | 1 VU: 268/250 ms p95, passed. 5 VUs: 1,256/1,296 ms p95, failed the 1,000 ms limit. Zero unexpected failures in all four runs; runner exit 99. | `performance/summary.md`, four raw exports, `performance/run_status.log` |
| Mutation | Completed 29 November. All 296 outcomes recorded across four intact databases. Raw result: 292 killed, four survived (98.65%). Gate: 100.0% of non-equivalent mutants killed against a 95.0% minimum, with no reported problems and exit 0. | `mutation/results/`, `mutation-summary-final.log`, `mutation-gate-final.log`, `status.log` |

The initial recovery attempt did not inject an outage: the service wrapper returned success while Redis still answered PING. Its log is preserved as `recovery-attempt1-invalid-injection.log`. The harness now checks reachability explicitly, and the rerun uses `redis-cli shutdown nosave` against only the disposable Redis instance. Initial static-serving failures, API-session/CSRF setup failures, selector corrections and the interrupted overlapping browser attempt are preserved separately. Use the final report for the verified 47-test result.

Remaining external evidence: a genuine accessibility remediation followed by same-screen after scans; protected-branch/PR workflow proof; student issue triage, vouch/assignment prerequisites, and student review. Do not label the default local Sonar gate as the repository's required CI gate.

## Stop-and-resume handoff - historical troubleshooting

Accessibility update, 29 November: the focused rack-label regression passed (one Chromium test and three login setup tests). Axe completed all three after scans. The Rack Add `label-title-only` finding dropped from five elements to two. Outer width, height and depth cleared. Weight and max weight remain. The original after JSON and `rack-label-regression-final.log` are saved under `../evidence/live-20261128/`. The later Lighthouse retry saved after reports for all three pages. Accessibility scores held at Rack Add 93, Device Add 100, and Rack Detail 100. See `lh_after_scores.json` and `a11y_issues_after.md`.

The run is complete. Keep this section for recovery history and reproducibility.

The user stopped further job launches. No restart or resume was executed for this handoff. A new helper, [`../runtime/resume_mutation_one_worker.py`](../runtime/resume_mutation_one_worker.py), was written but **has not been executed or runtime-validated**. It uses a sequential loop and Cosmic Ray's local distributor: one mutation test worker at a time, with the original 180-second timeout and unchanged 77-test command.

Docker initially worked outside the sandbox. Later, during the eight-worker attempt, its Linux engine returned HTTP 500 for container operations and `docker version`; NetBox timed out. WSL reported load averages around 323/244/107. The cause was not established. The last WSL termination command was aborted by the user and may have partially executed. **Do not assume the old workers, ZAP proxy, or orchestrator have stopped.** Restart only the named SQE container before resuming. Do not run either multi-worker runner again.

The first mutation attempt timed out while creating test databases and evaluated no mutants. Database preparation then passed 77 tests in each of four isolated workspaces. At repartitioning, the four canonical sessions contained 90 recorded results and 206 jobs without results. Eight shard databases were created for those 206 jobs. Their later outcomes and any partial merge are unverified because of the engine incident. The historical 292-killed/4-survived result is **not** a fresh final result.

### Database and workspace inventory

Host evidence root: `C:\Users\nofal\Documents\Projects\SQE-NetBox\tests\team\evidence\live-20261128`. It is bind-mounted at `/workspace/tests/team/evidence/live-20261128` inside `sqe-netbox-verification`.

| Database/artifact | Exact location or names | Role |
|---|---|---|
| Fresh canonical SQLite sessions | Host: `tests\team\evidence\live-20261128\mutation\results\{racks,devices,racks2,devices2}.sqlite`; container: `/workspace/tests/team/evidence/live-20261128/mutation/results/` | Final verification must read only these four canonical sessions, not add shards to their totals. |
| Pre-sharding SQLite checkpoint | Same evidence root, `mutation/partial-before-sharding/{racks,devices,racks2,devices2}.sqlite` | Preserves the 90 recorded pre-sharding outcomes. First one-worker recovery restores these after backing up current sessions. Nonterminal outcomes, if any, are retried. |
| Interrupted shard SQLite sessions | `mutation/shards/{racks_0,racks_1,racks_2,racks2_0,racks2_1,racks2_2,devices_0,devices_1}.sqlite` | Retain as incident evidence. Do not run a shard and its canonical session concurrently or count both. |
| Shard assignment map | `mutation/shards/assignments.json` | Exact mapping of the 206 job IDs to canonical sessions. |
| Initial failed baseline sessions/logs | `mutation-attempt1-baseline-timeouts/`, `mutation-attempt1.log` | Environment/setup timeouts, not killed mutants. |
| Original historical SQLite sessions | `tests/team/mutation/results/` | Imported evidence only; never overwrite or mix into the fresh score. |
| PostgreSQL physical data | `/var/lib/postgresql/15/main` **inside the existing SQE container** | Not a host bind mount or named volume. Preserve the container's writable layer. |
| PostgreSQL application/core test DBs | `netbox`, `test_netbox` on `127.0.0.1:5432` inside the SQE container | `test_netbox` was fully migrated and used by the successful whitebox run. |
| Original mutation PostgreSQL DBs | `test_sqe_mutation_racks`, `test_sqe_mutation_devices`, `test_sqe_mutation_racks2`, `test_sqe_mutation_devices2` | Used by the sequential recovery helper, one at a time. |
| Shard PostgreSQL DBs | `test_sqe_shard_racks_0`, `test_sqe_shard_racks_1`, `test_sqe_shard_racks_2`, `test_sqe_shard_racks2_0`, `test_sqe_shard_racks2_1`, `test_sqe_shard_racks2_2`, `test_sqe_shard_devices_0`, `test_sqe_shard_devices_1` | Retained; not used by the one-worker recovery. |
| Original isolated source copies | `/tmp/sqe-mutation/{racks,devices,racks2,devices2}/netbox` | Only these isolated model files are mutated by recovery. |
| Pristine source template | `/tmp/sqe-mutation/template/netbox` | Helper restores `dcim/models/racks.py` and `devices.py` in each isolated workspace and checks against mounted application source. |
| Configuration modules | `/tmp/sqe_configuration.py`, `/tmp/sqe_mutation_{racks,devices,racks2,devices2}.py` | Required runtime files. They survive a container restart, but not container deletion. |
| Interrupted shard workspaces/configs | `/tmp/sqe-shards/<tag>/netbox`, `/tmp/sqe_shard_<tag>.py` | Preserve for inspection; do not resume these with the old eight-worker orchestrator. |
| Sonar persistence | Docker volumes `sqe-verification_sonar_data`, `sqe-verification_sonar_ext` | Retain for dashboard screenshots. |

### Exact PowerShell: restart only SQE containers

These commands are for the user to run later. They were **not run** during handoff preparation. Do not delete/recreate the SQE container, prune Docker, remove volumes, shut down WSL, or restart Docker Desktop as part of this procedure. A shared-engine restart affects unrelated projects and needs a separate decision.

```powershell
Set-Location 'C:\Users\nofal\Documents\Projects\SQE-NetBox'
$sqeEvidence = Join-Path $PWD 'tests\team\evidence\live-20261128'

docker version
if ($LASTEXITCODE -ne 0) {
    throw 'Docker engine is still unavailable. Stop here; restarting only SQE containers requires a responsive engine. Do not automatically restart Docker Desktop or WSL.'
}

# Stops all old SQE exec workers and preserves its writable layer and PostgreSQL data.
docker restart --time 10 sqe-netbox-verification
if ($LASTEXITCODE -ne 0) { throw 'SQE container restart failed; do not launch mutation jobs.' }

# Keep the completed passive scanner off while mutation runs.
docker stop --time 10 sqe-verification-zap
if ($LASTEXITCODE -ne 0) { throw 'Could not confirm the SQE ZAP container is stopped.' }

$sqeDatabaseReady = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    docker exec sqe-netbox-verification pg_isready -h 127.0.0.1 -p 5432 -U netbox
    if ($LASTEXITCODE -eq 0) { $sqeDatabaseReady = $true; break }
    Start-Sleep -Seconds 3
}
if (-not $sqeDatabaseReady) { throw 'SQE PostgreSQL did not become ready; stop here.' }

docker exec sqe-netbox-verification ps -eo pid,args
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect SQE processes.' }
# Inspect the output: no cosmic-ray, run_mutation_*.py/.sh, or manage.py test
# process should remain. The NetBox runserver and PostgreSQL/Redis are expected.
```

For Sonar screenshots, separately restart only its existing container after mutation, or when memory permits:

```powershell
docker restart --time 10 sqe-verification-sonarqube-1
if ($LASTEXITCODE -ne 0) { throw 'SQE SonarQube restart failed.' }
# Dashboard: http://localhost:9000/dashboard?id=sqe-netbox-dcim
```

ZAP does not need to run to view its saved alert summary. If a later passive scan is deliberately needed, its existing container can be started with `docker start sqe-verification-zap`; this handoff does not launch another scan.

### Exact PowerShell: resume with one worker

After the restart and process inspection above, run this once in the same PowerShell session:

```powershell
$sqeResumeLog = Join-Path $sqeEvidence ('mutation-one-worker-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
docker exec sqe-netbox-verification python /workspace/tests/team/runtime/resume_mutation_one_worker.py --resume > $sqeResumeLog 2>&1
$sqeMutationExit = $LASTEXITCODE
"mutation-one-worker exit=$sqeMutationExit" | Add-Content (Join-Path $sqeEvidence 'status.log')
Get-Content -LiteralPath $sqeResumeLog -Tail 40
if ($sqeMutationExit -ne 0) { throw "Mutation recovery failed or remains incomplete. Inspect $sqeResumeLog before retrying." }
```

The helper first takes transaction-consistent SQLite backups into `mutation/checkpoint-one-worker-<UTC timestamp>/`. On its **first** invocation it restores the canonical sessions from `partial-before-sharding/`; it preserves later shard outcomes as incident evidence and conservatively reruns those 206 unverified jobs rather than trusting possible engine-stall timeouts. `mutation/one-worker-prepared.json` records that preparation. Later invocations keep newly completed canonical outcomes and resume only jobs still missing results; do not delete that marker casually.

Each session restores its isolated source, verifies the unit-suite copy matches the checkout, prepares its test database outside the timed baseline, requires the unmutated baseline to pass, then runs pending mutants sequentially. Original model source in the mounted checkout is never mutated. Missing `/tmp` workspaces/configuration or changed source/tests cause a stop; do not substitute historical results. Current sessions, logs, and retry job IDs are retained in the new checkpoint directory. No result is manually changed to killed or survived.

This recovery helper is newly prepared and unexecuted. If it fails, retain the checkpoint and exception; do not launch the old parallel runner as a fallback. If the engine stalls again, treat outcomes produced during the incident as unverified until reviewed.

### Verify all 296 outcomes before claiming completion

Run after the recovery command returns:

```powershell
docker exec sqe-netbox-verification python /workspace/tests/team/runtime/resume_mutation_one_worker.py --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Not all 296 mutation outcomes are valid and complete.' }

docker exec sqe-netbox-verification python /workspace/tests/team/mutation/summarize.py /workspace/tests/team/evidence/live-20261128/mutation/results
if ($LASTEXITCODE -ne 0) { throw 'Mutation summary failed.' }

docker exec sqe-netbox-verification python /workspace/tests/team/ci/check_mutation_gate.py /workspace/tests/team/evidence/live-20261128/mutation/results
if ($LASTEXITCODE -ne 0) { throw 'Mutation quality gate failed; inspect actual survivors and missing outcomes.' }
```

Required canonical counts: `racks=128`, `devices=61`, `racks2=95`, `devices2=12`, total **296** (277 standard and 19 custom mutants). Verification checks SQLite integrity, exact job/spec IDs, one result per job, no orphan results, and terminal killed/survived outcomes for every job. Required final line: `ALL: total=296 terminal=296 expected=296 complete=True`. The summary must show `other=0`. The quality gate separately requires at least 95% of non-equivalent mutants killed and no surviving non-equivalent custom mutant. Review the surviving job/operator/location identities against `mutation/equivalent_mutants.txt`; do not force the historical 292/4 counts or label a new survivor equivalent without justification.

After an engine recovery, also rerun the short recovery test **only after mutation is finished**, because the final added pre-outage probe assertion has not been executed yet:

```powershell
docker exec sqe-netbox-verification bash /workspace/tests/team/runtime/run_recovery.sh
if ($LASTEXITCODE -ne 0) { throw 'Final recovery check failed.' }
Get-Content (Join-Path $sqeEvidence 'recovery.log') -Tail 20
```

### Screenshots and submission still pending

All screenshots themselves remain to be captured. Existing completed reports do not require another expensive rerun unless the instructor requires live execution:

- Generator: both constraint before/after boundary sets in `constraints.log`.
- API: `api.log` showing 107 passed and the three strict expected failures.
- Whitebox: `whitebox.log` showing 77 passes, per-function coverage and justified lines 471/905; `coverage-gate.log` showing success.
- Browser: `playwright-final-report/` showing 47 passes; expand Aoun's UC1/UC2 and Nofal's UC3/UC4, keyboard focus-order attachment and AM-02/AM-04 denial/read-only attachments. From `tests/team/e2e/`, open with `npx.cmd playwright show-report ../evidence/live-20261128/playwright-final-report`.
- Accessibility **before**: Add Rack screen, original axe rule evidence and `browser-results/lh_before_rack-add.html` (accessibility 93). A genuine remediation and matching axe/Lighthouse **after** scans/screenshots are still missing. Do not create an after label without a fix.
- Sonar: dashboard, complexity and local gate at the saved project URL; retain `sonar-metrics.json`, `sonar-quality-gate.json` and `radon-racks.txt`. Whole-DCIM Sonar coverage is 3.8%; this is distinct from scoped business-rule coverage. One Sonar vulnerability observation still needs review.
- Passive security: saved `zap-alert-summary.log`, original `zap-alerts.json`, and `zap-browser.log` showing 20 passes. These are passive observations to triage, not proof of exploitation. Capture dependency-audit evidence and retain the versions.
- Performance: all four rows in `performance/summary.md` and exit statuses in `performance/run_status.log`; two 1-VU passes and two 5-VU latency failures must remain visible.
- Recovery: passing outage/restore/retry/duplicate-prevention lines in `recovery.log`; capture the final rerun after mutation completes.
- Mutation: **pending** final 296/296 verification, final gate, raw session/report paths and justified survivor review; capture only after the sequential recovery completes.
- GitHub: **pending** actual required-check failure blocking merge, genuine fail-before/pass-after fix PR checks, successful package job, run/PR URLs and artifacts. Local Sonar or local suite passes do not replace this evidence.

Before submission, students still need to review/explain every change, confirm use-case ownership and section registration, record actual effort/weekly controls/GQM, triage findings under their own identities, finish two RCAs and the final Pareto analysis, and reconcile the plan's mutation/performance criteria with the implemented gates without retroactively relaxing limits. Accessibility findings, the Python dependency advisory, e2e npm audit findings, the Sonar observation and 5-VU latency misses remain unresolved or untriaged. Release decision remains **hold**.

Do not create an issue on the student's behalf. Before any PR, satisfy the repository's open/approved issue, assignee and vouch/access requirements and required `Closes: #<number>` line. The protected branch must require the quality-gate check. The final completion report, PDF and submission ZIP including `.git` remain pending; include original evidence and the AI-use record, exclude session cookies/dependency caches/private configuration, and obtain student review. No commit, PR, final PDF or submission ZIP was created in this run.

The phase table below is the original handoff snapshot; this stop-and-resume section supersedes its runtime and completion claims.

| Phase | Owner | Imported result or current status | Evidence to collect |
|---|---|---|---|
| 1. Baseline and scope | Nofal | Claude reports a successful seed and API smoke test. Phase 1 scope and installation instructions are present. Section registration is unconfirmed. | Verify registration. Run the setup and seed on the team machine and save the smoke output. |
| 2. Plan and design | Both | Scope, requirements, use cases, traceability and risk register are present. Actual effort, schedule and individual use-case assignments are pending. | Assign two use cases per student and confirm ownership in Git. Record actual hours per area, risk review, weekly control actions and GQM metrics. |
| 3. OpenAPI and generator | Nofal | Spec, generated cases and a two-constraint demo are present. Claude reports 87 passes and two expected failures at this phase. | Run the generator, verify the committed cases match, and capture the before/after boundary values for both constraint edits. |
| 4. API and whitebox | Aoun (API), Nofal (whitebox) | Claude reports 107 API passes and three strict expected failures. The later mutation work increased the whitebox suite to 77 tests. | Run both suites on the pinned team commit. Save pytest/Django logs, coverage JSON/XML, API endpoint/status matrix, and justification for uncovered code. |
| 5. Mutation and CI | Nofal | Claude reports 292/296 mutants killed, four equivalent survivors and 15 survivor classifications. Historical mutation sessions are checked in. The revised GitHub workflow is unverified. | Keep fresh mutation logs and session results. Run the PR workflow with all gates enabled, retain check/deployment links, and capture the blocked PR and the documented fail-before/pass-after fix PR. Require the quality-gate check in branch protection. |
| 5. SonarQube | Aoun | Config present. Hand-calculated complexity of 11 has a Radon comparison. SonarQube result is pending. | Run the scan, capture the dashboard and metrics, compare the same function where the tool exposes that granularity, and retain the CI gate result. Coordinate runner access and secrets with Nofal. |
| 6. Browser and accessibility | Aoun, with two use cases per student | Claude reports TypeScript checking and Playwright listing only. The browser flow, keyboard and accessibility assertions await real runs. | Save Playwright HTML/JSON and failing traces, plus a screenshot of the report. Save the original Lighthouse and axe reports before the fix and repeat both after the same screen is fixed. |
| 6. Defensive security | Aoun | Imported dependency audit and HTTP observations are present. Browser-based role checks and passive ZAP evidence are pending. | Save the observed access matrix, passive ZAP report and alerts screenshot, and a fresh dependency audit with versions. Use the disposable local instance and synthetic accounts. |
| 7. Performance and recovery | Aoun | Codex checked the four imported k6 summaries and confirmed p95 of 585/601 ms at 1 VU and 1,226/1,176 ms at 5 VUs, with zero unexpected failures. All four missed the latency limits. Claude reports a passing recovery run. | Repeat the four k6 runs on the target machine with the original workload limits. Retain raw outputs and environment data. Run recovery with isolated Redis and save the log and screenshot showing failure, restored service and duplicate prevention. |
| Final submission | Both | Pending evidence and student review. | Students log and triage issues under their own identities, finish two RCAs and the Pareto analysis, calculate GQM and actual effort, then produce the completion report, PDF and ZIP including `.git`. |

## Decisions to resolve before the final report

- The test plan lists a provisional 80% mutation target. The implemented CI gate uses 95% for non-equivalent mutants and requires no surviving non-equivalent custom-operator mutants. Reconcile the plan with the justified gate.
- The test plan lists 500 ms at 5 VUs. The performance protocol used 500 ms at 1 VU and 1,000 ms at 5 VUs, both with fewer than 1% unexpected failures. Confirm which criterion was agreed before the benchmark. Preserve the recorded targets and results.
- The workspace check could not access WSL or a Docker Linux engine, and the Windows Python launcher could not start. Attempting to start Docker Desktop failed because the installation registry entry and launcher were absent. A reachable Ubuntu environment is needed for live runs.
- GitHub's issue search returned no open issue assigned to Nofal. The repository's PR submission requirements need an approved open assigned issue before creating evidence PRs.
- The 14 traceability rows were checked against the generated case IDs and API test names. The archived SQLite sessions were checked read-only and total 292 killed and four survived. Neither check constitutes a fresh execution of the tests.
- Current release assessment is **hold**. GitHub gate evidence, browser and static results are pending, and the measured sandbox performance missed its protocol targets.

## Team reruns and screenshot checklist

Use the Ubuntu setup in the README and a disposable seeded NetBox instance. Start NetBox once for the live API and browser checks. Save the commit SHA and keep the original reports alongside screenshots. Run the Redis outage test on its own.

| Owner | Run | Save and capture |
|---|---|---|
| Nofal | From `tests/team/`, run `bash scripts/demo_constraint_change.sh` and `bash scripts/unit_coverage.sh`. | Save both terminal logs. Capture the two before/after boundary sets and the per-function coverage table. |
| Aoun | From `tests/team/`, run `python -m pytest api_tests -rXx --junitxml=api-junit.xml`. If needed, run `python -m pytest api_tests -k API_X_015 -vv` to isolate the revised state test. | Save the JUnit report and screenshot the pytest summary with unexpected and expected outcomes visible. |
| Nofal | On a PR into a configured protected branch, run the updated SQE workflow. Reproduce the blocked case and run the documented fix from a failing revision through its passing revision. | Save the PR/run URLs and artifacts. Screenshot the failed required check blocking merge, then the fix PR's before/after checks and successful package job. |
| Aoun | From `tests/team/`, run `docker compose -f static/docker-compose.sonar.yml up -d`, configure the local scan token, then run `bash static/run_sonar.sh`. | Screenshot the dashboard, measured complexity and gate result. Keep credential values out of the images and logs. |
| Aoun with both use-case owners | From `tests/team/e2e/`, run `npm install`, `npx playwright install --with-deps chromium`, `npm test`, then `npm run report`. | Save the HTML report, JSON results and traces. Screenshot the Chromium results for the assigned use cases, keyboard test and access matrix. |
| Aoun | In `tests/team/e2e/`, run `A11Y_TAG=before npx playwright test tests/a11y_axe.spec.ts`, `LH_TAG=before npm run lh` and `node a11y_summary.mjs before`. Repeat all three with `after` once a finding is fixed. | Save both sets of original reports. Screenshot the same audited screen and rule or score before and after the fix. |
| Aoun | In `tests/team/e2e/`, run `bash zap/run_zap_passive.sh` on Linux with Docker and local NetBox running. From the repo root, run `pip-audit -r requirements.txt --format json --output sqe-pip-audit.json`. | Save the ZAP JSON, Playwright execution log and audit JSON. Screenshot the ZAP terminal alert summary while the run is visible and retain package versions and verified controls. |
| Aoun | From `tests/team/`, run `K6=k6 START_NETBOX=1 bash perf/run_perf.sh` on the target host with port 8000 free. With the app already running, use the existing-server invocation from the README. Separately run `python -m pytest recovery -s` with permission to stop only the disposable Redis instance. | Save the fresh k6 directory, including all four raw outputs and the exit-status log. Screenshot the summary table and the recovery terminal output. An exit of 99 records a real threshold miss. |
