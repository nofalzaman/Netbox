// UC-2 Mount a 2U server in a 12U rack (docs/02_use_cases.md). FR-07..11, BR-2, BR-5.
import { test, expect } from '@playwright/test';
import { api, ids, uniq, createRack, createDevice, devicesIn, cleanupRacks, createBtn, toast, pickPosition, NOT_ENOUGH_SPACE } from '../helpers';
let a: any, I: any; const racks: number[] = [];
test.use({ storageState: '.auth/technician.json' });
test.beforeAll(async () => { a = await api('technician'); I = await ids(a); });
test.afterAll(async () => { await cleanupRacks(a, racks); });
async function freshRack() { const r = await createRack(a, I.site, 12); racks.push(r.id); return r; }
const formUrl = (rack: number, face: string | null, name: string) =>
  `/dcim/devices/add/?site=${I.site}&rack=${rack}&role=${I.role}&device_type=${I.dt2u}&name=${name}` + (face ? `&face=${face}` : '');

async function mount(page: any, rack: number, unit: string, face: string | null = 'front') {
  const name = uniq('uc2'); await page.goto(formUrl(rack, face, name)); await pickPosition(page, unit); await createBtn(page).click(); return name;
}

test('UC2-MAIN mount 2U server at U10: confirmation, stored position and occupied units', async ({ page }) => {
  const rk = await freshRack(); const name = await mount(page, rk.id, 'U10');
  await expect(toast(page)).toContainText(`Created device ${name}`);
  const d = (await devicesIn(a, rk.id)); expect(d.length).toBe(1);
  expect(Number(d[0].position)).toBe(10); expect(d[0].face.value).toBe('front');
  const el = (await (await a.get(`/api/dcim/racks/${rk.id}/elevation/?face=front&limit=200`)).json()).results;
  const occ = el.filter((u: any) => u.device).map((u: any) => u.name);
  expect(occ).toEqual(expect.arrayContaining(['U10', 'U11'])); expect(occ).not.toContain('U12'); expect(occ).not.toContain('U9');
});

for (const [label, unit, pos] of [['top edge U11 fits (U11-U12)', 'U11', 11], ['bottom edge U1', 'U1', 1]] as const) {
  test(`UC2-ALT ${label}`, async ({ page }) => {
    const rk = await freshRack(); const name = await mount(page, rk.id, unit);
    await expect(toast(page)).toContainText(`Created device ${name}`);
    expect(Number((await devicesIn(a, rk.id))[0].position)).toBe(pos);
  });
}

test('UC2-ALT3 rear face: full-depth device also blocks the front face', async ({ page }) => {
  const rk = await freshRack(); const name = await mount(page, rk.id, 'U10', 'rear');
  await expect(toast(page)).toContainText(`Created device ${name}`);
  const again = await createDevice(a, I, rk.id, 10, 'front'); expect(again.status).toBe(400);
});

test('UC2-EXC1 U12 cannot hold a 2U device: error shown, nothing saved', async ({ page }) => {
  const rk = await freshRack(); await mount(page, rk.id, 'U12');
  await expect(page.getByText(NOT_ENOUGH_SPACE('U12'))).toBeVisible();
  await expect(page).toHaveURL(/\/dcim\/devices\/add\//);
  expect((await devicesIn(a, rk.id)).length).toBe(0);
});

test('UC2-EXC2 position taken after the form was opened: rejected, first device unchanged', async ({ page }) => {
  const rk = await freshRack(); const name = uniq('uc2s');
  await page.goto(formUrl(rk.id, 'front', name)); await pickPosition(page, 'U10');      // stale form selection
  const other = await createDevice(a, I, rk.id, 10); expect(other.status).toBe(201);       // someone else takes U10-U11
  await createBtn(page).click();
  await expect(page.getByText(NOT_ENOUGH_SPACE('U10'))).toBeVisible();
  const d = await devicesIn(a, rk.id); expect(d.length).toBe(1); expect(d[0].id).toBe(other.body.id); expect(Number(d[0].position)).toBe(10);
});

test('UC2-EXC3 position without a rack face is rejected', async ({ page }) => {
  // Suppress the face change event to retain an intentionally inconsistent form.
  // A normal clear asynchronously clears position too, racing submission and
  // legitimately saving an unpositioned device instead of testing rejection.
  const rk = await freshRack(); await page.goto(formUrl(rk.id, 'front', uniq('uc2f'))); await pickPosition(page, 'U10');
  await page.locator('#id_face').evaluate((e: any) => e.tomselect.clear(true));
  await expect(page.locator('#id_face')).toHaveValue('');
  expect(Number(await page.locator('#id_position').inputValue())).toBe(10);
  await createBtn(page).click();
  await expect(page.getByText('Must specify rack face when defining rack position.')).toBeVisible();
  expect((await devicesIn(a, rk.id)).length).toBe(0);
});
// Exc-E4 of the use-case document (position 1.25) is NOT reachable from the browser: the Position list only offers 0.5U steps.
// It is covered at unit level (UT_MUT_06) and API level (generated EP/BVA), documented as a UI-unreachable flow.
