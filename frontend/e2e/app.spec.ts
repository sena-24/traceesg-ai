import { expect, test } from '@playwright/test'

const PAGES = ['/app', '/app/documents', '/app/agents', '/app/evidence', '/app/questionnaire', '/app/analytics', '/app/conflicts', '/app/compliance', '/app/reports', '/app/audit']

test('register, load sample data, run workflow, visit every page without console errors', async ({ page }, info) => {
  const errors: string[] = []
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push(String(e)))
  const email = `e2e_${info.project.name}_${Date.now()}@test.io`
  await page.goto('/register')
  await page.getByPlaceholder('Your name').fill('E2E User')
  await page.getByPlaceholder('Organization').fill('E2E Org')
  await page.getByPlaceholder('Email').fill(email)
  await page.getByPlaceholder(/Password/).fill('password123')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/\/app$/)
  await page.getByRole('button', { name: /Load synthetic sample data/ }).click()
  await expect(page.getByText('5 processed').or(page.getByText('0 processed'))).toBeVisible()
  await page.goto('/app/agents')
  await page.getByRole('button', { name: 'Run workflow' }).click()
  await expect(page.locator('main')).toContainText(/Run #\d+\s*completed/, { timeout: 60_000 })
  for (const p of PAGES) {
    await page.goto(p)
    await page.waitForLoadState('networkidle')
    await expect(page.locator('main h1')).toBeVisible()
    if (info.project.name === 'desktop') await page.screenshot({ path: `e2e/shots/${p.replace(/\//g, '_') || 'root'}_${info.project.name}.png` })
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)
    expect(overflow, `horizontal page overflow on ${p}`).toBeFalsy()
  }
  expect(errors, errors.join('\n')).toEqual([])
})

test('failure injection and resume from the UI', async ({ page }, info) => {
  test.skip(info.project.name === 'mobile')
  await page.goto('/register')
  await page.getByPlaceholder('Your name').fill('Chaos')
  await page.getByPlaceholder('Organization').fill('Chaos Org')
  await page.getByPlaceholder('Email').fill(`chaos_${Date.now()}@test.io`)
  await page.getByPlaceholder(/Password/).fill('password123')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByRole('button', { name: /Load synthetic sample data/ }).click()
  await page.goto('/app/agents')
  await page.locator('select').first().selectOption('compliance')
  await page.locator('select').nth(1).selectOption('permanent')
  await page.getByRole('button', { name: 'Run workflow' }).click()
  await expect(page.getByRole('button', { name: /Resume from failure/ })).toBeVisible({ timeout: 60_000 })
  await page.screenshot({ path: 'e2e/shots/agents_failed.png' })
  await page.getByRole('button', { name: /Resume from failure/ }).click()
  await expect(page.locator('main')).toContainText(/Run #\d+\s*completed/, { timeout: 60_000 })
  await page.screenshot({ path: 'e2e/shots/agents_recovered.png' })
})
