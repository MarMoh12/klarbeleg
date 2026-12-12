import { expect, type Page, test } from '@playwright/test'

async function startDemo(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Demo starten' }).click()
  await expect(page.getByRole('heading', { name: 'Guten Tag, Miriam Albers' })).toBeVisible()
}

async function expectNoSidewaysScrolling(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  expect(overflow).toBeLessThanOrEqual(0)
}

test.beforeEach(async ({ page }) => {
  page.on('pageerror', (error) => {
    throw error
  })
  // Der Rundgang hat einen eigenen Test und soll hier nicht dazwischenkommen.
  await page.addInitScript(() => localStorage.setItem('klarbeleg-tour-angeboten', '1'))
})

test('Startseite zeigt, wovor Klarbeleg warnt', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('84,20 € Skonto sichern')).toBeVisible()
  await page.getByRole('button', { name: 'Doppelte Rechnung', exact: true }).click()
  await expect(page.getByText('haben Sie schon am')).toBeVisible()
  await page.getByRole('button', { name: 'Falsche Bankverbindung' }).click()
  await expect(page.getByText('gehört nicht zum bekannten Konto')).toBeVisible()
})

test('Besucher startet die Demo und öffnet eine Rechnung', async ({ page }) => {
  await startDemo(page)
  await expect(page.getByText('8 Rechnungen warten auf Ihre Prüfung')).toBeVisible()
  await page.getByRole('link', { name: /HT-2291/ }).click()
  await expect(page.getByRole('heading', { name: 'Werkzeug Hammerthal e.K.' })).toBeVisible()
  await expect(page.getByText(/sichert 18,52 € Skonto/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Verlauf' })).toBeVisible()
})

test('Kacheln der Übersicht führen zur gefilterten Liste', async ({ page }) => {
  await startDemo(page)
  await page.getByRole('link', { name: /Skonto in Gefahr/ }).click()
  await expect(page.getByLabel('Filter')).toHaveValue('discount')
  await expect(page.getByRole('status')).toHaveText('3 Rechnungen')
})

test('Suche findet Rechnungen und lässt sich aufheben', async ({ page }) => {
  await startDemo(page)
  await page.goto('/rechnungen')
  await page.getByLabel('Suchen').fill('Quellmoor')
  await expect(page.getByRole('status')).toHaveText('4 Rechnungen')
  await page.getByLabel('Suchen').fill('gibt es nicht')
  await expect(page.getByText('Keine Rechnung gefunden')).toBeVisible()
  await page.getByRole('button', { name: 'Filter und Suche aufheben' }).click()
  await expect(page.getByRole('status')).toHaveText('30 Rechnungen')
})

test('Rollenwechsel zeigt andere Aufgaben und Rechte', async ({ page }) => {
  await startDemo(page)
  await expect(page.getByRole('link', { name: 'Benutzer' })).toHaveCount(0)

  await page.getByLabel('Sie sind').selectOption({ label: 'Katrin Voss, Geschäftsführung' })
  await expect(page.getByRole('heading', { name: 'Guten Tag, Katrin Voss' })).toBeVisible()
  await expect(page.getByText('5 Rechnungen warten auf Freigabe')).toBeVisible()

  await page.getByLabel('Sie sind').selectOption({ label: 'Tobias Lenz, Büroleitung' })
  await expect(page.getByRole('heading', { name: 'Guten Tag, Tobias Lenz' })).toBeVisible()
  await page.goto('/benutzer')
  await page.getByRole('button', { name: 'Person hinzufügen' }).click()
  await page.getByLabel('Vorname').fill('Eva')
  await page.getByLabel('Nachname').fill('Neu')
  await page.getByLabel('E-Mail-Adresse').fill('eva.neu@example.com')
  await page.getByRole('button', { name: 'Hinzufügen', exact: true }).click()
  await expect(page.getByLabel('Rolle von Eva Neu')).toHaveValue('approver')
  await page.getByRole('button', { name: 'Eva Neu sperren' }).click()
  await expect(page.getByRole('button', { name: 'Eva Neu entsperren' })).toBeVisible()
})

test('Demo lässt sich zurücksetzen', async ({ page }) => {
  await startDemo(page)
  const firstInvoice = page.getByRole('link', { name: /AR-30377/ })
  const before = await firstInvoice.getAttribute('href')
  await page.getByRole('button', { name: 'Demo zurücksetzen' }).click()
  await page.getByRole('button', { name: 'Zurücksetzen', exact: true }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(firstInvoice).not.toHaveAttribute('href', before ?? '')
})

test('Ohne Demo führt ein direkter Link zur Startseite', async ({ page }) => {
  await page.goto('/rechnungen')
  await expect(page.getByText('Ihre Demo ist abgelaufen')).toBeVisible()
})

test('Keine Seite muss seitlich gescrollt werden', async ({ page }) => {
  await page.goto('/')
  await expectNoSidewaysScrolling(page)
  await startDemo(page)
  await page.getByLabel('Sie sind').selectOption({ label: 'Tobias Lenz, Büroleitung' })
  await expect(page.getByRole('heading', { name: 'Guten Tag, Tobias Lenz' })).toBeVisible()
  for (const [path, heading] of [
    ['/uebersicht', 'Guten Tag, Tobias Lenz'],
    ['/rechnungen', 'Rechnungen'],
    ['/lieferanten', 'Lieferanten'],
    ['/benutzer', 'Benutzer'],
    ['/impressum', 'Impressum'],
    ['/datenschutz', 'Datenschutz'],
  ] as const) {
    await page.goto(path)
    await expect(page.getByRole('heading', { name: heading, level: 1 })).toBeVisible()
    await page.waitForLoadState('networkidle')
    await expectNoSidewaysScrolling(page)
  }
})
