"""Keep only mutants inside the in-scope business-rule line ranges and the chosen operator set.
Usage: prune.py SESSION.sqlite START-END [START-END ...]"""
import sqlite3, sys, re, os
ROUND2 = os.environ.get('ROUND') == '2'   # round 2 = the operator families NOT used in round 1 (arithmetic/other)
db = sys.argv[1]; ranges = [tuple(map(int, r.split('-'))) for r in sys.argv[2:]]
KEEP = re.compile(r'^(core/(NumberReplacer|AddNot|ReplaceTrueWithFalse|ReplaceFalseWithTrue|ReplaceAndWithOr|ReplaceOrWithAnd|'
                  r'ReplaceUnaryOperator_Delete_Not|ZeroIterationForLoop|ReplaceComparisonOperator_.*|ReplaceBinaryOperator_(Add_Sub|Sub_Add|Add_Mul|Sub_Mul))|netbox_rules/.*)$')
c = sqlite3.connect(db); drop = []
for job, op, row in c.execute('select job_id, operator_name, start_pos_row from mutation_specs'):
    in_scope = any(a <= row <= b for a, b in ranges)
    wanted = (not KEEP.match(op)) if ROUND2 else bool(KEEP.match(op))
    if not in_scope or not wanted: drop.append(job)
for j in drop:
    for t in ('work_results', 'mutation_specs', 'work_items'): c.execute(f'delete from {t} where job_id=?', (j,))
c.commit()
n = c.execute('select count(*) from mutation_specs').fetchone()[0]
print('kept', n, 'dropped', len(drop))
for r in c.execute('select substr(operator_name,1,instr(operator_name,"_")-1 || "") from mutation_specs where 0'): pass
by = {}
for (op,) in c.execute('select operator_name from mutation_specs'): by[op.split('_')[0] if op.startswith('core/Replace') else op] = by.get(op.split('_')[0] if op.startswith('core/Replace') else op, 0) + 1
print(by)
