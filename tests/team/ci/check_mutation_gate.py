#!/usr/bin/env python3
"""Require four complete mutation sessions before applying the existing score rules."""
import math
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

EXPECTED = {'racks': 128, 'devices': 61, 'racks2': 95, 'devices2': 12}


def evaluate(directory, minimum=95):
    directory = Path(directory)
    problems = []
    if not math.isfinite(minimum) or not 0 <= minimum <= 100:
        raise ValueError('MIN_MUTATION_SCORE must be finite and between 0 and 100')
    equivalents_path = directory.parent / 'equivalent_mutants.txt'
    equivalents = set()
    if equivalents_path.is_file():
        equivalents = {
            key for line in equivalents_path.read_text(encoding='utf-8').splitlines()
            if (key := line.split('#', 1)[0].strip())
        }

    expected_files = {f'{name}.sqlite' for name in EXPECTED}
    extras = {p.name for p in directory.glob('*.sqlite')} - expected_files
    if extras:
        problems.append(f'unexpected sessions: {sorted(extras)}')
    killed = survived = equivalent_survivors = recorded = 0
    for name, expected in EXPECTED.items():
        path = directory / f'{name}.sqlite'
        if not path.is_file():
            problems.append(f'{name}: missing required session ({expected} mutants)')
            continue
        try:
            # Read-only: the gate never creates or repairs a missing session.
            with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as connection:
                if connection.execute('pragma quick_check').fetchall() != [('ok',)]:
                    raise ValueError('SQLite integrity check failed')
                items = [r[0] for r in connection.execute('select job_id from work_items')]
                specs = connection.execute(
                    'select job_id, operator_name, start_pos_row, start_pos_col from mutation_specs'
                ).fetchall()
                results = connection.execute(
                    'select job_id, test_outcome, worker_outcome from work_results'
                ).fetchall()
        except (sqlite3.Error, ValueError) as error:
            problems.append(f'{name}: invalid session: {error}')
            continue

        identities = [items, [r[0] for r in specs], [r[0] for r in results]]
        complete = all(len(ids) == len(set(ids)) == expected for ids in identities)
        complete = complete and set(identities[0]) == set(identities[1]) == set(identities[2])
        print(f'{name}: expected={expected} items={len(items)} specs={len(specs)} results={len(results)}')
        if not complete:
            problems.append(f'{name}: counts or job identities do not match the required {expected} mutants')
            continue

        by_id = {job: (outcome, worker) for job, outcome, worker in results}
        recorded += len(results)
        for job, operator, row, column in specs:
            outcome, worker = by_id[job]
            outcome = (outcome or 'none').lower()
            worker = (worker or 'none').lower()
            key = f'{name}:{row}:{column}:{operator}'
            if worker != 'normal' or outcome not in ('killed', 'survived') or not isinstance(operator, str):
                problems.append(f'{key}: outcome={outcome} worker={worker}')
            elif outcome == 'killed':
                killed += 1
            elif key in equivalents:
                equivalent_survivors += 1
            else:
                survived += 1
                if operator.startswith('netbox_rules'):
                    problems.append(f'non-equivalent custom survivor: {key}')

    expected_total = sum(EXPECTED.values())
    terminal = killed + survived + equivalent_survivors
    if recorded != expected_total or terminal != expected_total:
        problems.append(f'incomplete total: recorded={recorded} terminal={terminal} expected={expected_total}')
    score = 100 * killed / max(killed + survived, 1)
    raw_score = 100 * killed / max(terminal, 1)
    print(f'total={terminal}/{expected_total} killed={killed} equivalent_survivors={equivalent_survivors} '
          f'survived(non-equivalent)={survived} raw_score={raw_score:.2f}% '
          f'score={score:.1f}% (min {minimum}%)')
    print('problems:', problems or 'none')
    return score >= minimum and not problems


def main():
    if len(sys.argv) != 2:
        print('Usage: check_mutation_gate.py RESULTS_DIRECTORY', file=sys.stderr)
        return 1
    try:
        passed = evaluate(sys.argv[1], float(os.environ.get('MIN_MUTATION_SCORE', '95')))
    except (OSError, ValueError) as error:
        print(f'Mutation gate error: {error}', file=sys.stderr)
        return 1
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
