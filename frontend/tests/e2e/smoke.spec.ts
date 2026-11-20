import { expect, test } from '@playwright/test';

test('home page loads with the deal of the day', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /stop overpaying/i })).toBeVisible();
  await expect(page.getByText(/deal of the day/i)).toBeVisible();
  await expect(page.getByText(/demo|sample|pipeline/i)).toHaveCount(0);
});

test('search navigates to the phone catalog', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('searchbox', { name: /search phones/i }).fill('iPhone 17');
  await page.getByRole('button', { name: /^search$/i }).click();
  await expect(page).toHaveURL(/phones\?q=/);
  await expect(page.getByText(/\d+ phones?/).first()).toBeVisible();
});

test('compare page lists phones sold by both stores', async ({ page }) => {
  await page.goto('/compare');
  await expect(page.getByRole('heading', { name: /compare smarter/i })).toBeVisible();
  await expect(page.locator('.compare-row').first()).toBeVisible();
});

test('product page shows both store offers', async ({ page }) => {
  await page.goto('/product/iphone-17_256gb_new');
  await expect(page.getByRole('heading', { name: 'iPhone 17', level: 1 })).toBeVisible();
  await expect(page.getByText(/cheapest today/i)).toBeVisible();
});
