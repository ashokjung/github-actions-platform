import { expect, test } from '@playwright/test'

test('adds a campaign end to end', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('name').fill('Launch')
  await page.getByLabel('budget').fill('1000')
  await page.getByRole('button', { name: 'Add' }).click()
  await expect(page.getByText('Launch: 1000')).toBeVisible()
  await expect(page.getByTestId('total')).toHaveText('Total budget: 1000')
})
