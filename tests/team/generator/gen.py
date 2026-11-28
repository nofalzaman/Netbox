#!/usr/bin/env python3
"""Spec-driven test data generator: reads an OpenAPI 3 spec and emits EP classes and
3-point BVA values for every request-body property of every operation with a body.
Usage: gen.py --spec api/openapi.yaml --out generated [--ops createRack createDevice]
Each case changes exactly ONE field of an otherwise valid baseline body (one invalid value per test)."""
import argparse, json, copy, pathlib, decimal, yaml

D = decimal.Decimal
def num(x): 
    return int(x) if float(x).is_integer() else float(x)

def resolve(spec, schema):
    while '$ref' in schema:
        node = spec
        for p in schema['$ref'].lstrip('#/').split('/'): node = node[p]
        schema = node
    return schema

def baseline(props):
    return {k: v['x-example'] for k, v in props.items() if 'x-example' in v}

def numeric_cases(name, p):
    out = []; step = num(p.get('multipleOf', 1)); lo = p.get('minimum')
    hi = p.get('x-effective-maximum', p.get('maximum'))  # context-dependent limit (e.g. rack height - device height + 1)
    typ = p['type']
    if 'x-ref' in p:  # foreign key: only the baseline id exists; everything else is a not-found / type error
        return [('EP', 'valid-existing-id', p.get('x-example'), 'accept'), ('EP', 'invalid-zero', 0, 'reject'),
                ('EP', 'invalid-nonexistent-id', 999999, 'reject'), ('EP', 'invalid-type-string', 'abc', 'reject'),
                ('EP', 'invalid-null', None, p.get('x-null-expect', 'reject'))]
    if lo is not None:
        out += [('BVA', 'min-1', num(lo - step), 'reject'), ('BVA', 'min', num(lo), 'accept'), ('BVA', 'min+1', num(lo + step), 'accept')]
    if hi is not None:
        out += [('BVA', 'max-1', num(hi - step), 'accept'), ('BVA', 'max', num(hi), 'accept'), ('BVA', 'max+1', num(hi + step), 'reject')]
    if lo is not None and hi is not None:
        out.append(('EP', 'valid-mid', num((D(str(lo)) + D(str(hi))) / 2 // D(str(step)) * D(str(step))), 'accept'))
    if 'multipleOf' in p and lo is not None:
        out.append(('EP', 'invalid-not-multiple', num(D(str(lo)) + D(str(step)) / 2), 'reject'))
    if typ == 'integer':
        out.append(('EP', 'invalid-non-integer', (lo or 1) + 0.5 if 'multipleOf' not in p else (lo or 1) + 0.25, 'reject'))
    out += [('EP', 'invalid-type-string', 'abc', 'reject'), ('EP', 'invalid-null', None, p.get('x-null-expect', 'reject'))]
    return out

def string_cases(name, p):
    out = []; lo, hi = p.get('minLength'), p.get('maxLength')
    mk = lambda n: 'a' * n
    if 'enum' in p:
        out += [('EP', f'valid-enum-{v}', v, 'accept') for v in p['enum']]
        out += [('EP', 'invalid-enum', 'not-a-choice', 'reject'), ('EP', 'invalid-type-int', 123, 'reject'), ('EP', 'invalid-null', None, p.get('x-null-expect', 'reject'))]
        return out
    if lo is not None: out += [('BVA', 'len-min-1', mk(lo - 1), 'reject' if lo - 1 < lo else 'accept'), ('BVA', 'len-min', mk(lo), 'accept'), ('BVA', 'len-min+1', mk(lo + 1), 'accept')]
    if hi is not None: out += [('BVA', 'len-max-1', mk(hi - 1), 'accept'), ('BVA', 'len-max', mk(hi), 'accept'), ('BVA', 'len-max+1', mk(hi + 1), 'reject')]
    if lo is None: out.append(('EP', 'valid-empty', '', 'accept'))
    out += [('EP', 'invalid-type-int', 123, 'reject'), ('EP', 'invalid-null', None, p.get('x-null-expect', 'reject'))]
    return out

def generate(spec):
    cases = {}
    for path, item in spec['paths'].items():
        for method, op in item.items():
            body = op.get('requestBody', {}).get('content', {}).get('application/json')
            if not body or method != 'post': continue
            schema = resolve(spec, body['schema']); props = schema['properties']; req = set(schema.get('required', []))
            base = baseline(props); lst = []
            lst.append(dict(field='*', technique='EP', label='valid-baseline', value=None, expect='accept', body=copy.deepcopy(base)))
            for f, p in props.items():
                gen = numeric_cases if p['type'] in ('integer', 'number') else string_cases
                seen = set()
                for tech, label, val, exp in gen(f, p):
                    key = json.dumps(val); 
                    if key in seen and tech == 'EP': continue
                    seen.add(key); b = copy.deepcopy(base); b[f] = val
                    lst.append(dict(field=f, technique=tech, label=label, value=val, expect=exp, body=b, unique=bool(p.get('x-unique'))))
                if f in req:
                    b = copy.deepcopy(base); b.pop(f, None)
                    lst.append(dict(field=f, technique='EP', label='invalid-missing-required', value='<missing>', expect='reject', body=b))
            for i, c in enumerate(lst, 1): c['id'] = f"{op['operationId']}-{i:03d}"
            cases[op['operationId']] = dict(path=path, method=method.upper(), cases=lst)
    return cases

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--spec', default='api/openapi.yaml'); ap.add_argument('--out', default='generated')
    a = ap.parse_args(); spec = yaml.safe_load(open(a.spec)); res = generate(spec)
    out = pathlib.Path(a.out); out.mkdir(exist_ok=True, parents=True)
    for op, d in res.items():
        (out / f'{op}.json').write_text(json.dumps(d, indent=1))
        acc = sum(c['expect'] == 'accept' for c in d['cases']); bva = sum(c['technique'] == 'BVA' for c in d['cases'])
        print(f"{op:14s} {d['method']} {d['path']:20s} cases={len(d['cases']):3d} accept={acc:3d} reject={len(d['cases'])-acc:3d} BVA={bva:3d} EP={len(d['cases'])-bva:3d}")
if __name__ == '__main__': main()
