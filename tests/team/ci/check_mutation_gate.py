#!/usr/bin/env python3
"""Mutation gate: overall score >= MIN_MUTATION_SCORE and no surviving mutant from the custom business-rule operators
unless listed in mutation/equivalent_mutants.txt (documented equivalent mutants)."""
import sqlite3, glob, os, sys
MIN = float(os.environ.get('MIN_MUTATION_SCORE', '95')); d = sys.argv[1]
eq = set(l.split('#')[0].strip() for l in open(os.path.join(os.path.dirname(d.rstrip('/')), 'equivalent_mutants.txt')) if l.strip() and not l.startswith('#')) if os.path.exists(os.path.join(os.path.dirname(d.rstrip('/')), 'equivalent_mutants.txt')) else set()
k = s = 0; bad = []
for db in glob.glob(d + '/*.sqlite'):
    c = sqlite3.connect(db)
    for op, out, row, col, job in c.execute('select s.operator_name, r.test_outcome, s.start_pos_row, s.start_pos_col, s.job_id from mutation_specs s left join work_results r on r.job_id=s.job_id'):
        out = (out or 'none').lower()
        if out == 'killed': k += 1
        elif out == 'survived':
            key = f'{os.path.basename(db)[:-7]}:{row}:{col}:{op}'
            if key in eq: continue            # documented equivalent mutant: excluded from the denominator
            s += 1
            if op.startswith('netbox_rules'): bad.append(key)
        else: bad.append(f'{op}@{row} outcome={out}')
score = 100 * k / max(k + s, 1)
print(f'killed={k} survived(non-equivalent)={s} score={score:.1f}% (min {MIN}%)'); print('problems:', bad or 'none')
sys.exit(0 if score >= MIN and not bad else 1)
