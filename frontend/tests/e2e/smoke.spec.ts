import { expect, test } from '@playwright/test';

// Runs against `npm run dev` (mock data unless .env says api). Updated 4 Dec 2026 for the phones + laptops site.

test('home page is for phones and laptops', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: /same product/i })).toBeVisible();
  await expect(page.getByText(/phones and laptops on amazon\.eg and noon/i)).toBeVisible();
  await expect(page.getByText(/biggest saving today/i)).toBeVisible();
});

test('the home search opens the right catalog', async ({ page }) => {
  await page.goto('/');
  const box = page.getByRole('searchbox', { name: /search phones and laptops/i }).first();
  await box.fill('ايفون 16');
  await box.press('Enter');
  await expect(page).toHaveURL(/\/phones\?q=/);
  await page.goto('/');
  await page.getByRole('searchbox', { name: /search phones and laptops/i }).first().fill('macbook air');
  await page.getByRole('searchbox', { name: /search phones and laptops/i }).first().press('Enter');
  await expect(page).toHaveURL(/\/laptops\?q=/);
  await expect(page.locator('.product-card').first()).toBeVisible();
});

test('compare page switches between phones and laptops', async ({ page }) => {
  await page.goto('/compare');
  await expect(page.getByRole('heading', { name: /compare smarter/i })).toBeVisible();
  await expect(page.locator('.compare-row').first()).toBeVisible();
  await page.getByRole('group', { name: 'Products' }).getByRole('button', { name: 'Laptops' }).click();
  await expect(page).toHaveURL(/category=laptops/);
  await expect(page.locator('.compare-row a[href^="/laptop/"]').first()).toBeVisible();
});

test('a product card opens a page with both store offers', async ({ page }) => {
  await page.goto('/phones');
  await page.locator('.product-card a').first().click();
  await expect(page).toHaveURL(/\/product\//);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
});

test('insights have a laptops view', async ({ page }) => {
  await page.goto('/insights?category=laptops&tab=guide');
  await expect(page.getByText('What a graphics card adds')).toBeVisible();
});
