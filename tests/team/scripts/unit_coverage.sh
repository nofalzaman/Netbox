#!/usr/bin/env bash
# Whitebox unit tests + per-function statement/branch coverage for the in-scope business-rule module.
set -e; cd "$(dirname "$0")/../../../netbox"
coverage erase
coverage run --branch --include='dcim/models/racks.py,dcim/models/devices.py' manage.py test ../tests/team/unit --keepdb --noinput
coverage json -q -o /tmp/cov.json
python ../tests/team/scripts/fn_coverage.py /tmp/cov.json
