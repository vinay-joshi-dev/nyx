import { expect, test } from '@playwright/test';

test.describe('Nyx Platform UI & Navigation', () => {
  test('landing page renders Nyx branding and core architecture cards', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Autonomous multi-agent research with verifiable provenance.')).toBeVisible();
    await expect(page.getByText('12-Node LangGraph')).toBeVisible();
    await expect(page.getByText('Citation Validation')).toBeVisible();
  });

  test('login form validates missing credentials client-side', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByText('Enter a valid email address')).toBeVisible();
    await expect(page.getByText('Password is required')).toBeVisible();
  });

  test('unauthenticated dashboard access redirects to login', async ({ page }) => {
    await page.goto('/dashboard');
    await page.waitForURL('**/login');
    await expect(page.getByText('Sign in to your research desk')).toBeVisible();
  });
});
