#!/usr/bin/env bash
# Usage: SONAR_TOKEN=<token> ./run_sonar.sh   (SonarQube at http://localhost:9000; create token in My Account > Security)
set -euo pipefail
cd "$(dirname "$0")/../../.."          # repo root
( cd netbox && coverage run --branch --source=dcim manage.py test ../tests/team/unit --keepdb --noinput && coverage xml -o ../coverage.xml )
docker run --rm --network host -e SONAR_TOKEN -e SONAR_HOST_URL=${SONAR_HOST_URL:-http://localhost:9000} \
  -v "$PWD:/usr/src" sonarsource/sonar-scanner-cli -Dproject.settings=tests/team/static/sonar-project.properties
