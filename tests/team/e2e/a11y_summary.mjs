// Merge axe-core and Lighthouse findings for one tag (before|after); an issue found by both tools is counted ONCE.
import fs from 'fs'; const tag = process.argv[2] ?? 'before'; const dir = 'results';
const issues = new Map();  // key: page|ruleId|selector
const add = (page, rule, sel, impact, help, tool) => { const k = `${page}|${rule}|${sel}`; const e = issues.get(k) ?? { page, rule, element: sel, impact, help, tools: new Set() }; e.tools.add(tool); issues.set(k, e); };
for (const f of fs.readdirSync(dir).filter(f => f.startsWith(`axe_${tag}_`))) {
  const page = f.replace(`axe_${tag}_`, '').replace('.json', ''); const j = JSON.parse(fs.readFileSync(`${dir}/${f}`));
  for (const v of j.violations) for (const n of v.nodes) add(page, v.id, n.target.join(' '), v.impact, v.help, 'axe');
}
for (const f of fs.readdirSync(dir).filter(f => f.startsWith(`lh_${tag}_`) && f.endsWith('.json') && !f.endsWith('_scores.json'))) {
  const page = f.replace(`lh_${tag}_`, '').replace('.json', ''); const j = JSON.parse(fs.readFileSync(`${dir}/${f}`));
  for (const [id, a] of Object.entries(j.audits)) { if (a.score !== 0 || !a.details?.items) continue;
    for (const it of a.details.items) { const sel = it.node?.selector ?? ''; if (sel) add(page, id, sel, 'lighthouse', a.title, 'lighthouse'); } }
}
const rows = [...issues.values()]; const md = ['| Page | Rule | Element | Tools | User impact | Proposed fix |', '|---|---|---|---|---|---|',
  ...rows.map(r => `| ${r.page} | ${r.rule} | \`${r.element}\` | ${[...r.tools].join('+')} | ${r.impact}: ${r.help} | _fill in_ |`)].join('\n');
fs.writeFileSync(`${dir}/a11y_issues_${tag}.md`, md + `\n\nTotal unique issues: ${rows.length}\n`); console.log(md); console.log('unique issues:', rows.length);
