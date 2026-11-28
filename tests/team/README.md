# SQE Final Project - NetBox (DCIM) team tests
Upstream: https://github.com/netbox-community/netbox  | Licence: Apache-2.0
Baseline commit: 7d897955c5a3185bae6e33a8fa47f5fe2e2375fe (on main; release.yaml says 4.7.5, v4.7.5-50)
All team work lives in `tests/team/` (upstream tests earn no marks).

## Setup (Ubuntu 24.04, Python 3.12, PostgreSQL 16, Redis)
    sudo apt-get install -y postgresql redis-server libpq-dev build-essential python3-dev libjpeg-dev zlib1g-dev
    sudo service postgresql start && sudo service redis-server start
    sudo -u postgres psql -c "CREATE USER netbox WITH PASSWORD 'netbox_pw';" -c "CREATE DATABASE netbox OWNER netbox;"
    python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
    cp netbox/netbox/configuration_example.py netbox/netbox/configuration.py
    # edit configuration.py: ALLOWED_HOSTS=['*'], DATABASES USER/PASSWORD, SECRET_KEY (50+ chars)
    cd netbox && python manage.py migrate

## Seed / start / reset
    python manage.py shell -c "exec(open('../tests/team/scripts/seed.py').read(), {})"
    python manage.py runserver 127.0.0.1:8000 --noreload
    tests/team/scripts/reset_db.sh      # full reset + reseed

## Test accounts (synthetic)
| user | password | role | API token |
|---|---|---|---|
| sqe_admin | Admin#12345 | superuser | sqesqe_adminxxxxxxxxxxxxxxxxxxxxxxxxxxx (see seed.py) |
| technician | Tech#12345 | view/add/change/delete rack+device | sqetechnicianxxxxxxxxxxxxxxxxxxxxxxxxxx |
| auditor | Audit#12345 | view only | sqeauditorxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx |
Tokens are v1 (40 chars) because API_TOKEN_PEPPERS is unset locally.

## Workflows under test
WF1 Create rack: site exists -> POST /api/dcim/racks/ (u_height=12) -> rack saved, 0 devices.
WF2 Place device: rack exists -> POST /api/dcim/devices/ (2U type, position p) -> saved/occupies U p..p+1, else 400.
Shared record: rack.u_height / unit occupancy (WF1 sets it, WF2 consumes it).
Verified smoke result: start 10 -> 201; (same rack) 11, 12 -> 400 "already occupied or insufficient space".

## Running the tests (Phase 3-4)
    scripts/start.sh                         # starts Postgres, Redis, NetBox in the SAME shell you run tests from
    python generator/gen.py                  # regenerate EP/BVA cases from api/openapi.yaml
    python -m pytest                         # 107 API tests (+3 strict xfail = known defects)
    sudo -u postgres psql -c 'ALTER USER netbox CREATEDB;'   # once, needed by the Django test runner
    scripts/unit_coverage.sh                 # 67 whitebox tests + per-function coverage (first run creates test DB: ~10 min on 1 CPU, use --keepdb afterwards)
    pip install pytest pytest-django coverage pyyaml requests

## Mutation, static analysis and CI (Phase 5)
    pip install -e mutation                          # custom Cosmic Ray operators
    scripts/run_mutation.sh                          # round 1 (starts services, baseline-gated)
    scripts/run_mutation_round2.sh                   # round 2; scripts/resume_round2.sh resumes it
    scripts/rerun_survivors.sh                       # re-run survivors after adding tests
    python ci/check_mutation_gate.py mutation/results && python ci/check_coverage_gate.py coverage.json
    tests/team/static/run_sonar.sh                   # SonarQube scan (needs a running SonarQube + SONAR_TOKEN)
Cosmic Ray edits netbox/dcim/models/{racks,devices}.py IN PLACE; if a run is interrupted run `git checkout -- netbox/dcim/models/racks.py netbox/dcim/models/devices.py`.

## Browser, accessibility and security tests (Phase 6)
    cd e2e && npm install && npx playwright install chromium
    npx playwright test                                  # UC1-UC4, usability/keyboard, access matrix, axe (47 tests)
    A11Y_TAG=before npx playwright test tests/a11y_axe.spec.ts && LH_TAG=before npm run lh && node a11y_summary.mjs before
    NB_HOST=<LAN IP> ./zap/run_zap_passive.sh            # ZAP passive scan while the UC specs run (Docker)
    pip-audit -r requirements.txt --desc                 # dependency audit (result in docs/pip_audit_baseline.json)

## Performance and recovery (Phase 7)
    K6=/path/to/k6 START_NETBOX=1 perf/run_perf.sh      # 1 VU x2, 5 VUs x2 (10 s warm-up + 60 s measured each) -> perf/results/
    python -m pytest recovery -s                         # stops Redis (root), checks atomic failure, retry, no duplicate
