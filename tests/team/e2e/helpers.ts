import { APIRequestContext, Page, request, expect } from '@playwright/test';
export const BASE = process.env.NB_URL ?? 'http://127.0.0.1:8000';
// Synthetic API tokens created by scripts/seed.py: 'sqe' + username padded with x to 40 chars.
export const token = (u: string) => 'sqe' + u.padEnd(37, 'x').slice(0, 37);
export const uniq = (p = 'e2e') => `${p}-${Math.random().toString(16).slice(2, 8)}`;

export async function api(user = 'technician'): Promise<APIRequestContext> {
  // Keep token requests independent of the UI session inherited from test.use().
  // SessionAuthentication runs before token authentication and otherwise requires CSRF.
  return request.newContext({ baseURL: BASE, storageState: { cookies: [], origins: [] }, extraHTTPHeaders: { Authorization: `Token ${token(user)}`, Accept: 'application/json', 'Content-Type': 'application/json' } });
}
export async function ids(a: APIRequestContext) {
  const one = async (p: string) => (await (await a.get(p)).json()).results[0].id as number;
  return { site: await one('/api/dcim/sites/?slug=sqe-test-site'), dt2u: await one('/api/dcim/device-types/?slug=server-2u'), dt1u: await one('/api/dcim/device-types/?slug=server-1u'), role: await one('/api/dcim/device-roles/?slug=server') };
}
export async function createRack(a: APIRequestContext, siteId: number, h = 12) {
  const r = await a.post('/api/dcim/racks/', { data: { name: uniq('rk'), site: siteId, u_height: h, status: 'active' } });
  expect(r.status()).toBe(201); return await r.json();
}
export async function createDevice(a: APIRequestContext, I: any, rackId: number, pos: number | null, face = 'front', dt?: number) {
  const data: any = { name: uniq('dev'), device_type: dt ?? I.dt2u, role: I.role, site: I.site, status: 'active' };
  if (rackId) data.rack = rackId; if (pos !== null) { data.position = pos; data.face = face; }
  const r = await a.post('/api/dcim/devices/', { data }); return { status: r.status(), body: await r.json() };
}
export async function devicesIn(a: APIRequestContext, rackId: number) { return (await (await a.get(`/api/dcim/devices/?rack_id=${rackId}&limit=100`)).json()).results as any[]; }
export async function rackByName(a: APIRequestContext, name: string) { return await (await a.get(`/api/dcim/racks/?name=${name}`)).json(); }
export async function cleanupRacks(a: APIRequestContext, rackIds: number[]) {
  for (const id of rackIds) { for (const d of await devicesIn(a, id)) await a.delete(`/api/dcim/devices/${d.id}/`); await a.delete(`/api/dcim/racks/${id}/`); }
}
// --- UI helpers (NetBox enhances <select> with TomSelect; the real <select> is hidden) ---
export async function pickPosition(page: Page, unit: string) {
  await page.locator('#id_position + .ts-wrapper .ts-control').click();
  await page.getByRole('option', { name: new RegExp(`^${unit}$`) }).first().click();
}
export async function clearSelect(page: Page, selector: string) {
  await page.locator(selector).evaluate((el: any) => el.tomselect && el.tomselect.clear());
}
export const createBtn = (page: Page) => page.getByRole('button', { name: 'Create', exact: true });
export const saveBtn = (page: Page) => page.locator('button[name="_update"]');
export const toast = (page: Page) => page.locator('.toast-body');
export const NOT_ENOUGH_SPACE = (u: string) => `${u} is already occupied or does not have sufficient space to accommodate this device type: Server-2U (2.0U)`;
