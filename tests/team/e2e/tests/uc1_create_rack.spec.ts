// UC-1 Create a rack (docs/02_use_cases.md). FR-01..06, BR-1, BR-4. Postconditions are checked through the REST API.
import { test, expect } from '@playwright/test';
import { api, ids, uniq, createBtn, toast, rackByName, cleanupRacks } from '../helpers';
let a: any, I: any; const created: number[] = [];
test.beforeAll(async () => { a = await api('technician'); I = await ids(a); });
test.afterAll(async () => { await cleanupRacks(a, created); });

test.describe('technician', () => {
  test.use({ storageState: '.auth/technician.json' });
  const open = (page: any) => page.goto(`/dcim/racks/add/?site=${I.site}`);

  test('rack outer dimensions have visible labels associated with each control', async ({ page }) => {
    await open(page);
    for (const dimension of ['width', 'height', 'depth']) {
      const id = `id_outer_${dimension}`;
      const label = page.locator(`label[for="${id}"]`);
      await expect(label).toBeVisible();
      await expect(label).toHaveText(new RegExp(`outer ${dimension}`, 'i'));
      await expect(page.getByRole('spinbutton', { name: new RegExp(`^outer ${dimension}$`, 'i') })).toHaveAttribute('id', id);
    }
    await expect(page.getByRole('combobox', { name: 'Outer unit', exact: true })).toBeVisible();
  });

  test('UC1-MAIN create a 12U rack: confirmation shown, rack persisted with 0 devices', async ({ page }) => {
    const name = uniq('uc1'); await open(page);
    await page.locator('#id_name').fill(name); await page.locator('#id_u_height').fill('12'); await createBtn(page).click();
    await expect(toast(page)).toContainText(`Created rack ${name}`);
    await expect(page).toHaveURL(/\/dcim\/racks\/\d+\/$/);
    const r = await rackByName(a, name); expect(r.count).toBe(1); created.push(r.results[0].id);
    expect(r.results[0].u_height).toBe(12); expect(r.results[0].device_count).toBe(0);
  });

  for (const h of [1, 100]) {   // UC1-A1 / A2: both limits of BR-1 are accepted
    test(`UC1-ALT limit height ${h}U is accepted`, async ({ page }) => {
      const name = uniq('uc1h'); await open(page);
      await page.locator('#id_name').fill(name); await page.locator('#id_u_height').fill(String(h)); await createBtn(page).click();
      await expect(toast(page)).toContainText(`Created rack ${name}`);
      const r = await rackByName(a, name); created.push(r.results[0].id); expect(r.results[0].u_height).toBe(h);
    });
  }

  test('UC1-ALT3 "Create & Add Another" saves the rack and returns to an empty form', async ({ page }) => {
    const name = uniq('uc1a'); await open(page);
    await page.locator('#id_name').fill(name); await page.getByRole('button', { name: 'Create & Add Another' }).click();
    await expect(toast(page)).toContainText(`Created rack ${name}`);
    await expect(page).toHaveURL(/\/dcim\/racks\/add\//);
    const r = await rackByName(a, name); expect(r.count).toBe(1); created.push(r.results[0].id);
  });

  test('UC1-EXC1 height 101 is rejected with an actionable message and nothing is saved', async ({ page }) => {
    const name = uniq('uc1x'); await open(page);
    await page.locator('#id_name').fill(name); await page.locator('#id_u_height').fill('101'); await createBtn(page).click();
    await expect(page.getByText('Ensure this value is less than or equal to 100.')).toBeVisible();
    await expect(page).toHaveURL(/\/dcim\/racks\/add\//);
    expect((await rackByName(a, name)).count).toBe(0);
  });

  test('UC1-EXC1b height 0 is rejected (below the lower limit)', async ({ page }) => {
    const name = uniq('uc1z'); await open(page);
    await page.locator('#id_name').fill(name); await page.locator('#id_u_height').fill('0'); await createBtn(page).click();
    await expect(page.getByText('Ensure this value is greater than or equal to 1.')).toBeVisible();
    expect((await rackByName(a, name)).count).toBe(0);
  });

  test('UC1-EXC2 empty name is blocked (required field) and no rack is created', async ({ page }) => {
    await open(page); await page.locator('#id_u_height').fill('12'); await createBtn(page).click();
    // The browser blocks the submit natively (required attribute): the page does not navigate.
    await expect(page).toHaveURL(/\/dcim\/racks\/add\//);
    const msg = await page.locator('#id_name').evaluate((e: HTMLInputElement) => e.validationMessage);
    expect(msg.length).toBeGreaterThan(0);
  });
});

test.describe('auditor', () => {
  test.use({ storageState: '.auth/auditor.json' });
  test('UC1-EXC3 auditor cannot open the Add Rack page (403) and creates nothing', async ({ page }) => {
    const resp = await page.goto('/dcim/racks/add/');
    expect(resp!.status()).toBe(403);
    await expect(page.getByText('You do not have permission to access this page.')).toBeVisible();
  });
});
