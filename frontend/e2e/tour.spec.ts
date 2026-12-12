import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

test.beforeEach(({ page }) => {
  page.on('pageerror', (error) => {
    throw error
  })
})

test('Rundgang führt durch den wichtigsten Ablauf', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Demo starten' }).click()
  await expect(page.getByRole('dialog', { name: 'Kurzer Rundgang?' })).toBeVisible()
  await page.getByRole('button', { name: 'Rundgang starten' }).click()

  const tour = page.getByRole('region', { name: 'Rundgang' })
  await expect(tour.getByText('Schritt 1 von 6')).toBeVisible()
  await tour.getByRole('button', { name: 'Weiter' }).click()
  await tour.getByRole('button', { name: 'Rechnung hereinholen' }).click()
  await expect(tour.getByText('Ausgefüllt, ohne Abtippen')).toBeVisible()
  await expect(page.getByText('Die IBAN weicht von der bekannten Bankverbindung des Lieferanten ab.')).toBeVisible()

  await page.getByRole('button', { name: 'Zur Freigabe geben' }).click()
  await expect(tour.getByText('Freigabe per Mail')).toBeVisible()
  await tour.getByRole('button', { name: 'Zum Postausgang' }).click()
  await expect(tour.getByText('Die Mail an die Chefin')).toBeVisible()
  await page.getByRole('link', { name: 'Link aus der Mail öffnen' }).first().click()
  await expect(tour.getByText('Freigeben mit einem Klick')).toBeVisible()
  await page.getByRole('button', { name: 'Freigeben', exact: true }).click()
  await page.getByRole('button', { name: 'Ja, freigeben' }).click()
  await expect(page.getByText('Ihre Entscheidung ist gespeichert')).toBeVisible()
  await tour.getByRole('button', { name: 'Zum Abschluss' }).click()
  await expect(tour.getByRole('link', { name: 'Erstgespräch vereinbaren' })).toBeVisible()
  await tour.getByRole('button', { name: 'Selbst weiter umsehen' }).click()
  await expect(tour).toHaveCount(0)
  // Das Angebot kommt nur einmal.
  await page.reload()
  await expect(page.getByRole('dialog', { name: 'Kurzer Rundgang?' })).toHaveCount(0)
})

test('Rundgang lässt sich überspringen', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Demo starten' }).click()
  await page.getByRole('button', { name: 'Selbst umsehen' }).click()
  await expect(page.getByRole('region', { name: 'Rundgang' })).toHaveCount(0)
})

test('Beispielrechnung direkt von der Startseite', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /Doppelte Rechnung wird erkannt/ }).click()
  await expect(page.getByText(/Diese Rechnung haben Sie schon am/)).toBeVisible()
  await expect(page.getByRole('dialog', { name: 'Kurzer Rundgang?' })).toHaveCount(0)
})

async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze()
  const problems = results.violations.map((violation) => `${violation.id}: ${violation.nodes.map((node) => node.target.join(' ')).join(', ')}`)
  expect(problems).toEqual([])
}

test('Hauptseiten sind barrierearm (axe, WCAG 2.1 AA)', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('klarbeleg-tour-angeboten', '1'))
  await page.goto('/')
  await page.waitForTimeout(3500)
  await expectAccessible(page)
  await page.getByRole('button', { name: 'Demo starten' }).click()
  await expect(page.getByRole('heading', { name: /Guten Tag/ })).toBeVisible()
  await expectAccessible(page)
  await page.goto('/rechnungen')
  await expect(page.getByRole('status').filter({ hasText: 'Rechnungen' })).toBeVisible()
  await expectAccessible(page)
  await page.getByRole('button', { name: /Geänderte IBAN/ }).click()
  await expect(page.getByLabel('Rechnungsnummer')).toBeVisible()
  await expectAccessible(page)
  for (const path of ['/postausgang', '/export', '/lieferanten']) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
    await expectAccessible(page)
  }
})
