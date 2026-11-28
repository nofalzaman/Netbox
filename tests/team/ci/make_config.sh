#!/usr/bin/env bash
# Create netbox/configuration.py for CI (DB/Redis from the service containers).
set -euo pipefail
cd "$(dirname "$0")/../../../netbox/netbox"
cp configuration_example.py configuration.py
python - <<'PY'
import re, secrets
s = open('configuration.py').read()
s = s.replace("'USER': ''", "'USER': 'netbox'").replace("'PASSWORD': ''", "'PASSWORD': 'netbox_pw'")
s = s.replace("'HOST': 'localhost'", "'HOST': '127.0.0.1'")
s = re.sub(r"SECRET_KEY = ''", "SECRET_KEY = '" + secrets.token_urlsafe(60) + "'", s)
s = s.replace("ALLOWED_HOSTS = []", "ALLOWED_HOSTS = ['*']")
open('configuration.py', 'w').write(s)
PY
