// Lighthouse (accessibility, best-practices, SEO) on the key screen of each use case, logged in as the technician.
// Usage: LH_TAG=before node lighthouse/run_lighthouse.mjs   (NetBox must be running; Playwright Chromium must be installed)
import fs from 'fs'; import lighthouse from 'lighthouse'; import * as chromeLauncher from 'chrome-launcher'; import { chromium, request } from '@playwright/test';
const BASE = process.env.NB_URL ?? 'http://127.0.0.1:8000'; const TAG = process.env.LH_TAG ?? 'before'; fs.mkdirSync('results', { recursive: true });
const tok = 'sqe' + 'technician'.padEnd(37, 'x').slice(0, 37);
const api = await request.newContext({ baseURL: BASE, extraHTTPHeaders: { Authorization: `Token ${tok}`, 'Content-Type': 'application/json' } });
const one = async p => (await (await api.get(p)).json()).results[0].id;
const site = await one('/api/dcim/sites/?slug=sqe-test-site'), dt = await one('/api/dcim/device-types/?slug=server-2u'), role = await one('/api/dcim/device-roles/?slug=server');
const rack = await (await api.post('/api/dcim/racks/', { data: { name: 'lh-' + Date.now(), site, u_height: 12, status: 'active' } })).json();
const pages = { 'rack-add': `/dcim/racks/add/?site=${site}`, 'device-add': `/dcim/devices/add/?site=${site}&rack=${rack.id}&role=${role}&device_type=${dt}&face=front`, 'rack-detail': `/dcim/racks/${rack.id}/` };
// log in through the real form and reuse the session cookie for Lighthouse
const browser = await chromium.launch(); const ctx = await browser.newContext(); const pg = await ctx.newPage();
await pg.goto(BASE + '/login/'); await pg.locator('#id_username').fill('technician'); await pg.locator('#id_password').fill('Tech#12345'); await pg.getByRole('button', { name: 'Sign In' }).click(); await pg.waitForURL(u => !u.pathname.startsWith('/login'));
const cookie = (await ctx.cookies()).map(c => `${c.name}=${c.value}`).join('; ');
const chrome = await chromeLauncher.launch({ chromePath: chromium.executablePath(), chromeFlags: ['--headless=new', '--no-sandbox'] });
const summary = {};
for (const [name, path] of Object.entries(pages)) {
  const r = await lighthouse(BASE + path, { port: chrome.port, output: ['json', 'html'], logLevel: 'error', onlyCategories: ['accessibility', 'best-practices', 'seo'], extraHeaders: { Cookie: cookie }, formFactor: 'desktop', screenEmulation: { mobile: false, width: 1350, height: 940, deviceScaleFactor: 1, disabled: false }, throttlingMethod: 'provided' });
  fs.writeFileSync(`results/lh_${TAG}_${name}.json`, r.report[0]); fs.writeFileSync(`results/lh_${TAG}_${name}.html`, r.report[1]);
  summary[name] = Object.fromEntries(Object.entries(r.lhr.categories).map(([k, v]) => [k, Math.round(v.score * 100)])); console.log(name, summary[name]);
}
fs.writeFileSync(`results/lh_${TAG}_scores.json`, JSON.stringify(summary, null, 1));
await chrome.kill(); await browser.close(); await api.delete(`/api/dcim/racks/${rack.id}/`); await api.dispose();
