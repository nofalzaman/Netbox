// Section 4: automated access decisions (role x action). Every check records role, action, expected, observed, evidence.
import { test, expect, request } from '@playwright/test';
import * as fs from 'fs';
import { api, ids, uniq, createRack, cleanupRacks, token, BASE } from '../helpers';
const OUT = 'results/access_matrix.json';
type Row = { id: string; role: string; action: string; expected: string; observed: string; evidence: string; pass: boolean };
const rows: Row[] = [];
let a: any, I: any, rack: any;
test.beforeAll(async () => { fs.mkdirSync('results', { recursive: true }); a = await api('technician'); I = await ids(a); rack = await createRack(a, I.site, 12); });
test.afterAll(async () => { await cleanupRacks(a, [rack.id]); fs.writeFileSync(OUT, JSON.stringify(rows, null, 1)); });
const rec = (r: Row) => { rows.push(r); expect(r.observed, `${r.id}: ${r.role} ${r.action}`).toBe(r.expected); };

async function uiStatus(browser: any, role: string | null, path: string) {
  const ctx = await browser.newContext(role ? { storageState: `.auth/${role}.json` } : {}); const page = await ctx.newPage();
  const resp = await page.goto(path, { waitUntil: 'domcontentloaded' }); const out = { status: resp!.status(), url: page.url(), page, ctx }; return out;
}

test('AM-01 technician may open Add Rack (allowed)', async ({ browser }) => {
  const r = await uiStatus(browser, 'technician', '/dcim/racks/add/');
  rec({ id: 'AM-01', role: 'technician', action: 'GET /dcim/racks/add/', expected: '200', observed: String(r.status), evidence: `HTTP ${r.status}, url ${r.url}`, pass: r.status === 200 }); await r.ctx.close();
});
test('AM-02 auditor is denied Add Rack (denied)', async ({ browser }) => {
  const r = await uiStatus(browser, 'auditor', '/dcim/racks/add/'); const msg = await r.page.getByText('You do not have permission to access this page.').count();
  await test.info().attach('AM-02.png', { body: await r.page.screenshot(), contentType: 'image/png' });
  rec({ id: 'AM-02', role: 'auditor', action: 'GET /dcim/racks/add/', expected: '403', observed: String(r.status), evidence: `HTTP ${r.status}; permission message shown: ${msg > 0}`, pass: r.status === 403 && msg > 0 }); await r.ctx.close();
});
test('AM-03 auditor is denied Add Device (denied)', async ({ browser }) => {
  const r = await uiStatus(browser, 'auditor', '/dcim/devices/add/');
  rec({ id: 'AM-03', role: 'auditor', action: 'GET /dcim/devices/add/', expected: '403', observed: String(r.status), evidence: `HTTP ${r.status}`, pass: r.status === 403 }); await r.ctx.close();
});
test('AM-04 auditor may view a rack (allowed) but sees no Edit/Delete controls', async ({ browser }) => {
  const r = await uiStatus(browser, 'auditor', `/dcim/racks/${rack.id}/`); const edit = await r.page.getByRole('button', { name: 'Edit', exact: true }).count();
  await test.info().attach('AM-04.png', { body: await r.page.screenshot(), contentType: 'image/png' });
  rec({ id: 'AM-04', role: 'auditor', action: 'GET rack detail; look for Edit button', expected: '200/no-edit', observed: `${r.status}/${edit === 0 ? 'no-edit' : 'edit'}`, evidence: `HTTP ${r.status}, Edit buttons: ${edit}`, pass: r.status === 200 && edit === 0 }); await r.ctx.close();
});
test('AM-05 technician sees Edit control on the same rack (allowed)', async ({ browser }) => {
  const r = await uiStatus(browser, 'technician', `/dcim/racks/${rack.id}/`); const edit = await r.page.getByRole('button', { name: 'Edit', exact: true }).count();
  rec({ id: 'AM-05', role: 'technician', action: 'GET rack detail; look for Edit button', expected: '200/edit', observed: `${r.status}/${edit > 0 ? 'edit' : 'no-edit'}`, evidence: `HTTP ${r.status}, Edit buttons: ${edit}`, pass: r.status === 200 && edit > 0 }); await r.ctx.close();
});
test('AM-06 auditor API create rack is denied (denied)', async () => {
  const au = await api('auditor'); const resp = await au.post('/api/dcim/racks/', { data: { name: uniq('am'), site: I.site, u_height: 12 } });
  rec({ id: 'AM-06', role: 'auditor', action: 'POST /api/dcim/racks/', expected: '403', observed: String(resp.status()), evidence: `HTTP ${resp.status()} ${(await resp.text()).slice(0, 120)}`, pass: resp.status() === 403 });
});
test('AM-07 technician API create rack is allowed (allowed)', async () => {
  const resp = await a.post('/api/dcim/racks/', { data: { name: uniq('am'), site: I.site, u_height: 12 } }); const body = await resp.json();
  rec({ id: 'AM-07', role: 'technician', action: 'POST /api/dcim/racks/', expected: '201', observed: String(resp.status()), evidence: `HTTP ${resp.status()} id ${body.id}`, pass: resp.status() === 201 });
  if (body.id) await a.delete(`/api/dcim/racks/${body.id}/`);
});
test('AM-08 anonymous user is redirected to login (denied)', async ({ browser }) => {
  const ctx = await browser.newContext(); const page = await ctx.newPage(); await page.goto('/dcim/racks/', { waitUntil: 'domcontentloaded' });
  const redirected = /\/login\/\?next=\/dcim\/racks\//.test(page.url());
  rec({ id: 'AM-08', role: 'anonymous', action: 'GET /dcim/racks/', expected: 'login-redirect', observed: redirected ? 'login-redirect' : page.url(), evidence: page.url(), pass: redirected }); await ctx.close();
});
test('AM-09 technician is denied user administration, admin is allowed', async ({ browser }) => {
  const t = await uiStatus(browser, 'technician', '/users/users/'); const ad = await uiStatus(browser, 'sqe_admin', '/users/users/');
  rec({ id: 'AM-09a', role: 'technician', action: 'GET /users/users/', expected: '403', observed: String(t.status), evidence: `HTTP ${t.status}`, pass: t.status === 403 });
  rec({ id: 'AM-09b', role: 'sqe_admin', action: 'GET /users/users/', expected: '200', observed: String(ad.status), evidence: `HTTP ${ad.status}`, pass: ad.status === 200 });
  await t.ctx.close(); await ad.ctx.close();
});
