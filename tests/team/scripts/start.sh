#!/usr/bin/env bash
# Start Postgres, Redis and NetBox dev server (127.0.0.1:8000).
service postgresql start >/dev/null 2>&1 || true
service redis-server start >/dev/null 2>&1 || true
cd "$(dirname "$0")/../../../netbox"
nohup python manage.py runserver 127.0.0.1:8000 --noreload --insecure > /tmp/netbox_server.log 2>&1 &
for i in $(seq 1 40); do curl -sf -o /dev/null http://127.0.0.1:8000/api/status/ -H "Authorization: Token sqeauditor$(printf x%.0s $(seq 1 30))" && echo "NetBox up" && exit 0; sleep 1; done
echo "NetBox failed to start"; tail -20 /tmp/netbox_server.log; exit 1
