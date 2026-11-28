#!/usr/bin/env python3
"""Coverage gate for the in-scope business-rule module: every statement and branch must be covered except the
two lines proven unreachable (docs/06_whitebox_mcc_mcdc.md, U1/U2). Any other gap fails the build."""
import json, sys
JUSTIFIED = {('dcim/models/racks.py', 471), ('dcim/models/devices.py', 905)}
SCOPE = {'dcim/models/racks.py': [(427, 473), (499, 505), (573, 611)], 'dcim/models/devices.py': [(843, 931)]}
cov = json.load(open(sys.argv[1]))['files']; bad = []
for path, ranges in SCOPE.items():
    c = cov[[k for k in cov if k.endswith(path)][0]]
    for a, b in ranges:
        bad += [(path, l) for l in c['missing_lines'] if a <= l <= b and (path, l) not in JUSTIFIED]
        bad += [(path, f'branch {x[0]}->{x[1]}') for x in c['missing_branches'] if a <= x[0] <= b and (path, x[0] + 1) not in JUSTIFIED and (path, x[1]) not in JUSTIFIED]
print('uncovered (unjustified):', bad or 'none')
sys.exit(1 if bad else 0)
