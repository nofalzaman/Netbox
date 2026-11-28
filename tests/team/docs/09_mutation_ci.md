# 09 - Mutation testing and CI quality gate (Phase 5)
Tool: **Cosmic Ray** 8.x with a local plugin `mutation/cr_netbox_ops` (3 custom business-rule operators). Scope = business-rule module (same line ranges as docs/06): `Rack.clean`, `Rack.units`, `Rack.get_available_units`, `Device.clean` placement block. Test command: Django unit suite (77 tests). Run: `scripts/run_mutation.sh` (round 1), `scripts/run_mutation_round2.sh` / `scripts/resume_round2.sh` (round 2), `scripts/rerun_survivors.sh` (re-execute survivors after new tests).
## Validity note (important)
The first run reported 100% because PostgreSQL was down and every test run failed on a DB connection, so every mutant looked killed. It was discarded. The scripts now start services and run `cosmic-ray baseline` first (the unmutated suite must pass) - a mutation score is meaningless without that gate.
## Operators
| Operator | Origin | Business rule | Mutation |
|---|---|---|---|
| core: NumberReplacer, AddNot, And/Or swap, comparison replacers (Eq, NotEq, Lt, LtE, Gt, GtE, Is, IsNot), Add/Sub/Mul/Mod replacers, unary delete-not, zero-iteration loop, exception replacer | Cosmic Ray | generic | standard |
| **HalfUnitGranularity** | custom | BR-5 position granularity | literal 0.5 -> 1 / 0.25 |
| **DropBlockingCondition** | custom | BR-2 placement decision | replaces one operand of the `rack_face is None or d.face == rack_face or full_depth` chain with False |
| **RuleBoundaryShift** | custom | BR-1/BR-3 limits | `>`<->`>=`, `<`<->`<=` on comparisons involving u_height, starting_unit, position, units |
## Results
| Round | Mutants | Killed | Survived | Notes |
|---|---|---|---|---|
| 1 (core boundary/boolean/number operators + 3 custom, 128 racks + 61 devices) | 189 | 176 | 13 | 93.1% (custom 89.5%) |
| 2 (arithmetic/other operator families, 95 racks + 12 devices) | 107 | 105 | 2 | 98.1% |
| Combined before new tests | 296 | 281 | 15 | 94.9% |
| **Combined after killing tests** | **296** | **292** | **4** | **98.6%; 100% of non-equivalent mutants** |
Custom operators: 19 mutants, 18 killed (94.7%), the 1 survivor is equivalent (racks:598).
## Survivor analysis (15 survivors; 11 killed by new tests, 4 equivalent)
| # | Location | Mutant | Class | Action |
|---|---|---|---|---|
| 1 | racks:431 | `!=` -> `>` (location.site_id vs site_id) | missing test (direction) | UT_MUT_01 reverse direction |
| 2 | racks:431 | `!=` -> `is not` | weak test data (small ints are interned) | UT_MUT_02 ids > 256 |
| 3 | racks:573 | default u_height 1.0 -> 0.0 | weak assertion | UT_MUT_03 U12.5 not available |
| 4 | racks:585 | `position__gte=1` -> 2 | missing test | UT_MUT_04 device at U1 |
| 5 | racks:585 | `position__gte=1` -> 0 | missing test | UT_MUT_05 unvalidated row at 0.5 ignored |
| 6 | devices:875 | `% 0.5` -> `% 0.25` (custom) | weak assertion (field name only; later fit check also rejected 1.25) | UT_MUT_06 asserts message "increments of 0.5" |
| 7-9 | devices:847/851/857 | `!=` -> `is not` | weak test data (same cached object) | UT_MUT_07/08/09 re-fetched instances |
| 10-11 | racks:504 (round 2) | `u_height + starting_unit` -> `\|` / `^` | missing test (even height hides it) | UT_UNITS_04 odd height, ascending branch |
| 12 | racks:470 | `!=` -> `is not` | **equivalent** - dead code (unreachable, docs/06 U1) | register |
| 13 | racks:598 | step 0.5 -> 0.25 (custom) | **equivalent** - extra values only raise the caught ValueError | register |
| 14 | devices:875 | `% 0.5` -> `% -0.5` | **equivalent** - same zero-remainder behaviour | register |
| 15 | devices:886 | `u_height == 0` -> `<= 0` | **equivalent** - field is positive-only | register |
Equivalents are recorded with reasons in `mutation/equivalent_mutants.txt` (used by the gate).
## CI quality gate (`.github/workflows/sqe-team-ci.yml`, on every pull request)
Steps (no `continue-on-error`, no `|| true`): install -> migrate + seed -> generated data must equal the spec (git diff) -> API/integration tests -> unit tests with coverage -> **coverage gate** -> mutation run -> **mutation gate** -> SonarQube scan -> **SonarQube quality gate** -> `deploy` job (needs: quality-gate).
| Gate | Threshold | Justification (from evidence) |
|---|---|---|
| Coverage | every in-scope statement/branch covered except the 2 proven-unreachable lines | 78/80 measured; the rest is unreachable by construction, so any new gap is a real regression |
| Mutation | >= 95% of non-equivalent mutants killed and zero survivors from custom operators | measured 100% after fixes; 95% leaves room for one surviving arithmetic mutant on a legitimate change; the custom operators encode the business rules so none may survive |
| Sonar | quality gate on new code (default "Sonar way": no new bugs/vulnerabilities, coverage on new code >= 80%, duplication < 3%) | configured in SonarQube; record the actual gate result |
Local self-tests: coverage gate exit 0; mutation gate exit 0 with the equivalent register and exit 1 without it (survivors present) - proves the gate can block.
## Manual steps (cannot be done from the sandbox)
1. Push the repo to GitHub; Settings > Secrets: `SONAR_TOKEN`, `SONAR_HOST_URL` (SonarQube must be reachable from the runner: SonarCloud or a public/self-hosted instance).
2. Settings > Branches > protect `sqe-team-baseline`/`main`: require status check **quality-gate**, require PR, block merge on failure.
3. Evidence PR 1 (blocked): branch that weakens a test or breaks a rule (e.g. change `position__gte=1` to 2 in racks.py) -> pipeline fails -> screenshot/link the failed run, leave PR unmerged.
4. Evidence PR 2 (fix, fails before / passes after): fix DEF-002 (add `nulls_distinct=False` unique constraint or a validation) with its test `test_API_X_010` flipped from xfail to a normal assertion; show the red run on the test-only commit and the green run after the fix.
5. Run SonarQube (docs/08) and record the metrics.
