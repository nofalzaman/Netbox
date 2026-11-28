"""Report statement + branch coverage for the in-scope functions only (coverage.py json input)."""
import json, ast, sys
cov = json.load(open(sys.argv[1]))['files']
SCOPE = {'dcim/models/racks.py': [('Rack', 'clean'), ('Rack', 'units'), ('Rack', 'get_available_units')],
         'dcim/models/devices.py': [('Device', 'clean', 'placement block: site/location/rack/face/position checks')]}
tot = [0, 0, 0, 0]
for path, items in SCOPE.items():
    key = [k for k in cov if k.endswith(path)][0]; c = cov[key]
    tree = ast.parse(open(path).read())
    for it in items:
        cls, fn = it[0], it[1]
        node = [f for k in ast.walk(tree) if isinstance(k, ast.ClassDef) and k.name == cls for f in k.body if isinstance(f, ast.FunctionDef) and f.name == fn]
        a, b = node[0].lineno, node[0].end_lineno
        if path.endswith('devices.py'): a, b = 843, 931   # placement block of Device.clean (lines up to the IP validation)
        ex = [l for l in c['executed_lines'] if a <= l <= b]; mi = [l for l in c['missing_lines'] if a <= l <= b]
        mb = [x for x in c['missing_branches'] if a <= x[0] <= b]
        print(f"{cls}.{fn:22s} {a}-{b}: stmts {len(ex)}/{len(ex)+len(mi)}  missing lines {mi}  missing branches {mb}")
