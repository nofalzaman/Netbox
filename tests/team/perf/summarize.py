"""Summarise k6 summary exports against the limits fixed before the runs. Usage: summarize.py results/"""
import json, sys, glob, os
LIMITS = {1: 500, 5: 1000}; FAIL = 1.0
print('| Run | VUs | p95 (ms) | limit (ms) | requests/s | unexpected failures | verdict |'); print('|---|---|---|---|---|---|---|')
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'run_*vu_*.summary.json'))):
    vus = int(os.path.basename(f).split('_')[1].replace('vu', '')); m = json.load(open(f))['metrics']
    p95 = m['http_req_duration{name:place,phase:measured}']['p(95)']; rps = m['http_reqs{name:place,phase:measured}']['rate']
    fail = m['unexpected_failures{phase:measured}']['value'] * 100
    ok = p95 <= LIMITS[vus] and fail < FAIL
    print(f"| {os.path.basename(f).replace('.summary.json','')} | {vus} | {p95:.0f} | {LIMITS[vus]} | {rps:.1f} | {fail:.2f}% | {'PASS' if ok else 'FAIL'} |")
