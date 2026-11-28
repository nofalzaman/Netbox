// Section 3: two automated usability tests, one per workflow, run with the technician test account.
import { test, expect } from '@playwright/test';
import { api, ids, uniq, createRack, createBtn, toast, rackByName, cleanupRacks } from '../helpers';
test.use({ storageState: '.auth/technician.json' });
let a: any, I: any; const racks: number[] = [];
test.beforeAll(async () => { a = await api('technician'); I = await ids(a); });
test.afterAll(async () => { await cleanupRacks(a, racks); });

// WF1: rejected value first -> the message must tell the user what to correct -> correct it -> confirmation.
test('USAB-WF1 create rack: rejected height gives actionable error, correction succeeds', async ({ page }) => {
  const name = uniq('usab'); await page.goto(`/dcim/racks/add/?site=${I.site}`);
  await page.locator('#id_name').fill(name); await page.locator('#id_u_height').fill('101'); await createBtn(page).click();
  const err = page.getByText('Ensure this value is less than or equal to 100.');
  await expect(err).toBeVisible();                       // error explains the limit (what to correct)
  await expect(page.locator('#id_u_height')).toHaveValue('101');   // the user's input is preserved, no retyping needed
  await page.locator('#id_u_height').fill('12'); await createBtn(page).click();
  await expect(toast(page)).toContainText(`Created rack ${name}`);
  const r = await rackByName(a, name); racks.push(r.results[0].id);
});

// WF2: keyboard-only navigation through the device form (focus order, reach required fields and the submit button, submit with Enter).
test('USAB-WF2 place device: keyboard navigation reaches required fields in order and submits the form', async ({ page }) => {
  const rk = await createRack(a, I.site, 12); racks.push(rk.id); const name = uniq('kbd');
  await page.goto(`/dcim/devices/add/?site=${I.site}&rack=${rk.id}&role=${I.role}&device_type=${I.dt2u}&face=front`);
  // NetBox wraps selects in TomSelect: map the focused element back to the underlying field id (e.g. id_role-ts-control -> id_role)
  const focused = () => page.evaluate(() => { const e = document.activeElement as HTMLElement | null; if (!e) return ''; const id = e.id || ''; return id.replace(/-ts-control$/, '') || (e.getAttribute('name') ?? e.tagName); });
  await page.locator('#id_name').focus(); await page.keyboard.type(name);
  const seen: string[] = [await focused()];
  for (let i = 0; i < 60; i++) { await page.keyboard.press('Tab'); const f = await focused(); if (seen[seen.length - 1] !== f) seen.push(f); if (f === '_create') break; }
  test.info().attach('focus-order.json', { body: JSON.stringify(seen, null, 1), contentType: 'application/json' });
  const required = ['id_role', 'id_device_type', 'id_site', 'id_status'];
  const idx = required.map(r => seen.indexOf(r)); expect(idx.every(i => i >= 0), `required fields not reached by keyboard: ${seen}`).toBeTruthy();
  expect([...idx].sort((x, y) => x - y)).toEqual(idx);            // required fields are visited in the expected (document) order
  expect(seen[seen.length - 1]).toBe('_create');                   // focus reaches the submit button
  await page.keyboard.press('Enter');                              // keyboard can submit
  await expect(toast(page)).toContainText(`Created device ${name}`);
});
