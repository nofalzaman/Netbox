// Section 3: full axe-core scan of the key screen of each use case. Tag runs with A11Y_TAG=before|after.
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import * as fs from 'fs';
import { api, ids, createRack, cleanupRacks } from '../helpers';
test.use({ storageState: '.auth/technician.json' });
const TAG = process.env.A11Y_TAG ?? 'before';
let a: any, I: any, rack: any;
test.beforeAll(async () => { fs.mkdirSync('results', { recursive: true }); a = await api('technician'); I = await ids(a); rack = await createRack(a, I.site, 12); });
test.afterAll(async () => { await cleanupRacks(a, [rack.id]); });
const pages = () => ({
  'rack-add': `/dcim/racks/add/?site=${I.site}`,
  'device-add': `/dcim/devices/add/?site=${I.site}&rack=${rack.id}&role=${I.role}&device_type=${I.dt2u}&face=front`,
  'rack-detail': `/dcim/racks/${rack.id}/`,
});
for (const key of ['rack-add', 'device-add', 'rack-detail']) {
  test(`AXE ${key} (${TAG})`, async ({ page }) => {
    await page.goto((pages() as any)[key]); await page.waitForLoadState('networkidle');
    const res = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
    const slim = res.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, helpUrl: v.helpUrl, nodes: v.nodes.map(n => ({ target: n.target, html: n.html.slice(0, 160), summary: n.failureSummary })) }));
    fs.writeFileSync(`results/axe_${TAG}_${key}.json`, JSON.stringify({ url: page.url(), passes: res.passes.length, violations: slim }, null, 1));
    test.info().annotations.push({ type: 'axe-violations', description: String(slim.length) });
    expect(Array.isArray(slim)).toBeTruthy();    // the scan itself must run; findings are reported, not failed (they are the deliverable)
  });
}
