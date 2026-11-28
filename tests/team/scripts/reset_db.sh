#!/usr/bin/env bash
# Reset NetBox DB to a clean seeded state between test runs.
set -euo pipefail
cd "$(dirname "$0")/../../../netbox"
su postgres -c "psql -q -c 'DROP DATABASE IF EXISTS netbox;' -c 'CREATE DATABASE netbox OWNER netbox;'"
python manage.py migrate --no-input >/dev/null
python manage.py shell -c "exec(open('../tests/team/scripts/seed.py').read(), {})"
