// UC-3 Relocate or unmount a device (BR-3 state change). Success toast wording for edits is "Modified device <name>".
import { test, expect } from '@playwright/test';
import { api, ids, createRack, createDevice, devicesIn, cleanupRacks, saveBtn, toast, pickPosition, clearSelect, NOT_ENOUGH_SPACE } from '../helpers';
let a: any, I: any; const racks: number[] = [];
test.beforeAll(async () => { a = await api('technician'); I = await ids(a); });
test.afterAll(async () => { await cleanupRacks(a, racks); });
async function setup() { const rk = await createRack(a, I.site, 12); racks.push(rk.id); const d = (await createDevice(a, I, rk.id, 10)).body; return { rk, d }; }
const get = async (id: number) => await (await a.get(`/api/dcim/devices/${id}/`)).json();

test.describe('technician', () => {
  test.use({ storageState: '.auth/technician.json' });
  test('UC3-MAIN move a server from U10 to U5: old units freed', async ({ page }) => {
    const { rk, d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`); await pickPosition(page, 'U5'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified device ${d.name}`);
    expect(Number((await get(d.id)).position)).toBe(5);
    expect((await createDevice(a, I, rk.id, 10)).status).toBe(201);   // U10-U11 are free again
  });
  test('UC3-ALT1 move onto its own old units (U9 overlaps U10) is allowed', async ({ page }) => {
    const { d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`); await pickPosition(page, 'U9'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified device ${d.name}`); expect(Number((await get(d.id)).position)).toBe(9);
  });
  test('UC3-ALT2 unmount (clear position): rack kept, position null (state S2 -> S1)', async ({ page }) => {
    const { rk, d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`); await clearSelect(page, '#id_position'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified device ${d.name}`);
    const g = await get(d.id); expect(g.position).toBeNull(); expect(g.rack.id).toBe(rk.id);
  });
  test('UC3-ALT3 remove from rack entirely (S2 -> S0)', async ({ page }) => {
    const { d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`);
    for (const f of ['#id_position', '#id_face', '#id_rack']) await clearSelect(page, f);
    await saveBtn(page).click(); await expect(toast(page)).toContainText(`Modified device ${d.name}`);
    const g = await get(d.id); expect(g.rack).toBeNull(); expect(g.position).toBeNull();
  });
  test('UC3-EXC1 move onto a position taken meanwhile: rejected, device keeps its position', async ({ page }) => {
    const { rk, d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`); await pickPosition(page, 'U6');
    expect((await createDevice(a, I, rk.id, 6)).status).toBe(201);
    await saveBtn(page).click(); await expect(page.getByText(NOT_ENOUGH_SPACE('U6'))).toBeVisible();
    expect(Number((await get(d.id)).position)).toBe(10);
  });
  test('UC3-EXC2 clearing the rack prevents an inconsistent mounted state', async ({ page }) => {
    const { d } = await setup(); await page.goto(`/dcim/devices/${d.id}/edit/`); await clearSelect(page, '#id_rack'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified device ${d.name}`);
    // The UI clears dependent placement values. Raw inconsistent API writes are
    // separately rejected, with the original state verified by API_X_015.
    const g = await get(d.id); expect(g.rack).toBeNull(); expect(g.position).toBeNull(); expect(g.face).toBeNull();
  });
});
test.describe('auditor', () => {
  test.use({ storageState: '.auth/auditor.json' });
  test('UC3-EXC3 auditor cannot edit a device (403)', async ({ page }) => {
    const { d } = await setup(); const r = await page.goto(`/dcim/devices/${d.id}/edit/`); expect(r!.status()).toBe(403);
    await expect(page.getByText('You do not have permission to access this page.')).toBeVisible();
  });
});
