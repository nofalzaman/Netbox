"""Summarise Cosmic Ray sessions: killed / survived / score per operator family (standard vs custom)."""
import sqlite3, sys, glob, collections
tot = collections.Counter(); rows = []
for db in sorted(glob.glob(sys.argv[1] + '/*.sqlite')):
    c = sqlite3.connect(db)
    for op, out, line in c.execute('select s.operator_name, r.test_outcome, s.start_pos_row from mutation_specs s left join work_results r on r.job_id=s.job_id'):
        fam = 'custom' if op.startswith('netbox_rules') else 'standard'
        out = (out or 'none').lower(); tot[(fam, out)] += 1; tot[('all', out)] += 1
for fam in ('standard', 'custom', 'all'):
    k = tot[(fam, 'killed')]; s = tot[(fam, 'survived')]; o = sum(v for (f, _), v in tot.items() if f == fam)
    print(f'{fam:9s} total={o:4d} killed={k:4d} survived={s:4d} other={o-k-s:3d} score={100*k/max(o-(o-k-s),1):.1f}%')
