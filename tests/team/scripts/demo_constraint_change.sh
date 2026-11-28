#!/usr/bin/env bash
# Viva demo: change two constraints in the spec, regenerate, and diff the generated BVA values.
set -e; cd "$(dirname "$0")/.."
cp api/openapi.yaml /tmp/openapi_changed.yaml
sed -i 's/minimum: 1, maximum: 100, x-example: 12/minimum: 2, maximum: 64, x-example: 12/' /tmp/openapi_changed.yaml   # u_height 1..100 -> 2..64
sed -i 's/minLength: 1, maxLength: 100/minLength: 3, maxLength: 50/' /tmp/openapi_changed.yaml                          # rack name 1..100 -> 3..50
python generator/gen.py --spec /tmp/openapi_changed.yaml --out /tmp/generated_changed
python - <<'PY'
import json
for f in ('u_height','name'):
    for tag,path in (('before','generated/createRack.json'),('after','/tmp/generated_changed/createRack.json')):
        cs=[c for c in json.load(open(path))['cases'] if c['field']==f and c['technique']=='BVA']
        print(f'{f:9s}{tag:7s}', [(c['label'], len(c['value']) if f=='name' else c['value'], c['expect'][0]) for c in cs])
PY
