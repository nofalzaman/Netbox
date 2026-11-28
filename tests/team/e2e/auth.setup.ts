import { test as setup, expect } from '@playwright/test';
// Log in once per role through the real login form and store the session for the specs.
const USERS = [['technician', 'Tech#12345'], ['auditor', 'Audit#12345'], ['sqe_admin', 'Admin#12345']];
for (const [user, pw] of USERS) {
  setup(`login as ${user}`, async ({ page }) => {
    await page.goto('/login/');
    await page.locator('#id_username').fill(user);
    await page.locator('#id_password').fill(pw);
    await page.getByRole('button', { name: 'Sign In' }).click();
    await expect(page.locator('.toast-body')).toContainText(`Logged in as ${user}`);
    await page.context().storageState({ path: `.auth/${user}.json` });
  });
}
