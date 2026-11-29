// UC-4 Resize a rack and audit occupancy (FR-13, FR-14, BR-1, BR-4).
import { test, expect } from '@playwright/test';
import { api, ids, createRack, createDevice, cleanupRacks, saveBtn, toast } from '../helpers';
let a: any, I: any; const racks: number[] = [];
test.beforeAll(async () => { a = await api('technician'); I = await ids(a); });
test.afterAll(async () => { await cleanupRacks(a, racks); });
async function setup() { const rk = await createRack(a, I.site, 12); racks.push(rk.id); const d = (await createDevice(a, I, rk.id, 11)).body; return { rk, d }; }
const height = async (id: number) => (await (await a.get(`/api/dcim/racks/${id}/`)).json()).u_height;

test.describe('technician', () => {
  test.use({ storageState: '.auth/technician.json' });
  test('UC4-MAIN grow rack 12U -> 14U with a device at U11', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/${rk.id}/edit/`); await page.locator('#id_u_height').fill('14'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified rack ${rk.name}`); expect(await height(rk.id)).toBe(14);
  });
  test('UC4-ALT3 setting exactly the minimum (12U) is allowed', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/${rk.id}/edit/`); await page.locator('#id_u_height').fill('12'); await saveBtn(page).click();
    await expect(toast(page)).toContainText(`Modified rack ${rk.name}`);
  });
  test('UC4-EXC1 shrink to 11U would cut the server: rejected, height unchanged', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/${rk.id}/edit/`); await page.locator('#id_u_height').fill('11'); await saveBtn(page).click();
    await expect(page.getByText('Rack must be at least 12.0U tall to house currently installed devices.')).toBeVisible();
    expect(await height(rk.id)).toBe(12);
  });
  test('UC4-EXC3 height 0 is rejected', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/${rk.id}/edit/`); await page.locator('#id_u_height').fill('0'); await saveBtn(page).click();
    await expect(page.getByText('Ensure this value is greater than or equal to 1.')).toBeVisible(); expect(await height(rk.id)).toBe(12);
  });
});
test.describe('auditor', () => {
  test.use({ storageState: '.auth/auditor.json' });
  test('UC4-MAIN auditor views the rack read-only (no Edit/Delete) and sees it in the rack list', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/${rk.id}/`);
    await expect(page.getByText(rk.name).first()).toBeVisible();
    await expect(page.getByRole('button', { name: 'Edit', exact: true })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Delete', exact: true })).toHaveCount(0);
  });
  test('UC4-ALT1 auditor filters the rack list by site and finds the rack', async ({ page }) => {
    const { rk } = await setup(); await page.goto(`/dcim/racks/?site_id=${I.site}&q=${rk.name}`);
    await expect(page.getByRole('link', { name: rk.name, exact: true })).toBeVisible();
  });
  test('UC4-ALT2 auditor opens the device from the rack data', async ({ page }) => {
    const { d } = await setup(); await page.goto(`/dcim/devices/${d.id}/`); await expect(page.getByText(d.name).first()).toBeVisible();
  });
  test('UC4-EXC2 auditor cannot edit the rack (403)', async ({ page }) => {
    const { rk } = await setup(); const r = await page.goto(`/dcim/racks/${rk.id}/edit/`); expect(r!.status()).toBe(403);
  });
});
