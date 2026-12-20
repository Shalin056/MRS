// Real-browser tests: the whole site (website, gateway and recommendation
// service with the real data), clicked through like a visitor would.
import { expect, test } from '@playwright/test';

test('a visitor searches for a movie and gets suggestions', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Every story you loved/ })).toBeVisible();

  await page.getByRole('combobox', { name: 'Movie title' }).fill('Toy Story');
  await page.getByRole('option', { name: /^Toy Story \(1995\)/ }).click();

  await expect(page).toHaveURL(/\/movie\/862$/);
  await expect(page.getByRole('region', { name: 'Now showing: Toy Story' })).toBeVisible();
  // Ten suggestions, and Toy Story 2 should be among the best picks.
  await expect(page.locator('.grid .card')).toHaveCount(10);
  await expect(page.locator('.grid')).toContainText('Toy Story 2');
});

test('the memoir fills up and the site gains colour', async ({ page }) => {
  await page.goto('/memoir');
  const colour = () => page.evaluate(() => document.documentElement.style.getPropertyValue('--memoir'));
  expect(await colour()).toBe('0');

  await page.getByRole('button', { name: 'See an example' }).click();
  await expect(page.getByRole('list', { name: 'Your memoir' }).getByRole('listitem')).toHaveCount(3);
  expect(await colour()).toBe('0.6'); // 3 of 5 movies needed for full colour
  await expect(page.getByText(/Because you love/)).toBeVisible();
  await expect(page.locator('.grid .card').first()).toBeVisible();

  // The memoir is still there after a refresh.
  await page.reload();
  await expect(page.getByRole('list', { name: 'Your memoir' }).getByRole('listitem')).toHaveCount(3);
});

test('A4 A5 A7 Back, refresh and shared links work', async ({ page }) => {
  await page.goto('/movie/155?show=story'); // a shared link: The Dark Knight, story & cast
  await expect(page.getByRole('region', { name: 'Now showing: The Dark Knight' })).toBeVisible();
  await expect(page.getByRole('radio', { name: 'Similar story & cast' })).toHaveAttribute('aria-checked', 'true');
  await expect(page).toHaveTitle('Movies like The Dark Knight · Memoirly');

  await page.getByRole('tab', { name: 'Top rated' }).click();
  await expect(page).toHaveURL(/\/top-rated$/);
  await page.reload();
  await expect(page.getByRole('tab', { name: 'Top rated' })).toHaveAttribute('aria-selected', 'true');

  await page.goBack();
  await expect(page.getByRole('region', { name: 'Now showing: The Dark Knight' })).toBeVisible();
});

test('the details pop-up opens and closes', async ({ page }) => {
  await page.goto('/top-rated');
  await page.getByRole('button', { name: /^About / }).first().click();
  const details = page.getByRole('dialog');
  await expect(details).toBeVisible();
  await expect(details.getByText('Feature presentation')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(details).toBeHidden();
});
