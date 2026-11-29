# Mutation CI reliability

The hosted runner shutdowns in run 46269192761 affected the rack sessions after their baselines and mutant selection. The logs do not establish the cause. The two device sessions finished; their original artifacts remain in that run. Local results remain separate from hosted results.

## Execution and evidence

- One `mutation-plan` job uses Cosmic Ray 8.9.0 to generate all four canonical SQLite sessions: racks 128, devices 61, racks2 95 and devices2 12.
- The 296 canonical job IDs are partitioned into 19 disjoint batches of at most 16 mutants. Eight separate hosted runners may run batches concurrently; each executes one mutation worker at a time.
- Every batch requires the unmutated 77-test suite to pass. Database preparation occurs outside the unchanged 180-second test budget. Both baseline and mutation engine/test descendants run with a 1,024 MiB address-space limit. Memory failures of the controller cannot be converted into completed outcomes. As with the original Cosmic Ray policy, a mutant test that fails or times out is killed.
- A controller prints completed/pending counts every 15 seconds. Each batch uploads its SQLite database and completion metadata, including incomplete checkpoints when the runner remains alive to upload them. A hard runner loss can still lose that batch, but it cannot erase the other completed batches.
- Rerunning failed jobs in the same workflow run can restore completed normal outcomes from an earlier attempt of that exact batch. The plan digest, checkout revision, source/test/config fingerprints, engine version and resource budget must match. Incomplete/exception records are re-executed; earlier attempt artifacts remain separate. A new workflow run creates a new plan and starts fresh.
- Aggregation rejects missing batches, duplicate artifacts within an attempt, substituted specifications, changed source fingerprints and incomplete latest attempts. Actual outcomes are copied to the four canonical sessions without inventing or relabeling results.
- The final existing mutation gate still requires all 296 matching records, a minimum 95% non-equivalent score and zero non-equivalent custom survivors. The equivalent-mutant register is unchanged.

## Parallel checks and packaging

The functional/coverage/Sonar `verification` job runs alongside mutation batches. The final `quality-gate` job requires every batch and verification to succeed, verifies provenance, merges the results and applies the strict score gate. Packaging depends only on that final gate. Optional checkpoint download failure permits a fresh execution; it never bypasses mutation tests or the final gate.

Artifacts are `sqe-mutation-plan`, `sqe-shard-<batch>-attempt-<attempt>`, `sqe-reports` and `sqe-verified-mutation-results`. The last artifact includes the merged SQLite sessions and provenance record. Hosted results must not be claimed complete until that gate succeeds. Performance misses and other recorded release risks remain independent of CI completion.

## Local validation of the replacement

On 2026-11-29, all 28 gate/controller regression tests passed on Linux, including the real process memory-limit check. An isolated copy of the actual application generated the full 296-mutant plan and executed `racks2-02`, a 16-mutant batch targeting the rack unit-range arithmetic at line 505. Its 77-test unmutated baseline passed under the same limit; all 16 outcomes were `NORMAL/KILLED`, with no pending or exceptional outcomes. Mutation execution took approximately 150 seconds after preparation and baseline. This bounded local sample validates the runner mechanism; it is not a substitute for the complete hosted result.
