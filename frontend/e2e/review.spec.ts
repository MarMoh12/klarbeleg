import { expect, type Page, test } from '@playwright/test'

async function startDemo(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Demo starten' }).click()
  await expect(page.getByRole('heading', { name: /Guten Tag/ })).toBeVisible()
  await page.goto('/rechnungen')
}

// Kleinstes gültiges PNG: ein weißer Bildpunkt.
const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC',
  'base64',
)

test.beforeEach(({ page }) => {
  page.on('pageerror', (error) => {
    throw error
  })
})

test('E-Rechnung wird ohne Abtippen gelesen und zur Freigabe gegeben', async ({ page }) => {
  await startDemo(page)
  await page.getByRole('button', { name: /E-Rechnung/ }).click()
  await expect(page.getByLabel('Rechnungsnummer')).toHaveValue('EW-88241')
  await expect(page.getByLabel('Brutto')).toHaveValue('1447,52')
  await expect(page.getByText('Aus der E-Rechnung (ZUGFeRD) gelesen, ohne KI.')).toBeVisible()
  await expect(page.getByRole('img', { name: 'Seite 1 der Rechnung' })).toBeVisible()
  await expect(page.getByRole('img', { name: 'Seite 2 der Rechnung' })).toHaveCount(0)

  await page.getByRole('button', { name: 'Zur Freigabe geben' }).click()
  await expect(page.getByText('In Freigabe', { exact: true })).toBeVisible()
  await expect(page.getByText('Zur Freigabe gegeben')).toBeVisible()
})

test('Foto ohne lesbare Daten wird von Hand ergänzt', async ({ page }) => {
  await startDemo(page)
  await page.getByRole('button', { name: 'Dateien auswählen' }).click()
  await page.locator('input[type=file]').first().setInputFiles({ name: 'foto.png', mimeType: 'image/png', buffer: PNG })
  await expect(page.getByLabel('Rechnungsnummer')).toBeVisible()
  await expect(page.getByText('Nicht gefunden').first()).toBeVisible()

  await page.getByRole('button', { name: 'Zur Freigabe geben' }).click()
  await expect(page.getByText(/Bitte ergänzen Sie: Lieferant/)).toBeVisible()

  await page.getByLabel('Lieferant').selectOption({ label: 'Tankhof Nebelitz' })
  await page.getByLabel('Rechnungsnummer').fill('TN-12001')
  await page.getByLabel('Rechnungsdatum').fill('2026-12-01')
  await page.getByLabel('Fällig am').fill('2026-12-15')
  await page.getByLabel('Netto').fill('100')
  await page.getByLabel('Umsatzsteuer').fill('19')
  await page.getByLabel('Brutto').fill('1.19x')
  await page.getByRole('button', { name: 'Speichern und zur Freigabe' }).click()
  await expect(page.getByText('Bitte als Betrag eingeben')).toBeVisible()
  await page.getByLabel('Brutto').fill('119,00')
  await page.getByRole('button', { name: 'Speichern und zur Freigabe' }).click()
  await expect(page.getByText('In Freigabe', { exact: true })).toBeVisible()
  await expect(page.getByText('Angaben geändert')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Tankhof Nebelitz' })).toBeVisible()
})

test('Falsche Datei bekommt eine verständliche Meldung', async ({ page }) => {
  await startDemo(page)
  await page.locator('input[type=file]').first().setInputFiles([
    { name: 'a.png', mimeType: 'image/png', buffer: PNG },
    { name: 'programm.pdf', mimeType: 'application/pdf', buffer: Buffer.from('MZ kein pdf') },
  ])
  await expect(page.getByText(/programm\.pdf:.*nicht lesen/)).toBeVisible()
  await expect(page.getByText('1 Rechnung hinzugefügt. Sie wird jetzt gelesen.')).toBeVisible()
})

test('Freigeber sehen keine Ablage und können nichts ändern', async ({ page }) => {
  await startDemo(page)
  await page.getByLabel('Sie sind').selectOption({ label: 'Katrin Voss, Geschäftsführung' })
  await expect(page.getByRole('heading', { name: 'Guten Tag, Katrin Voss' })).toBeVisible()
  await page.goto('/rechnungen')
  await expect(page.getByText('Rechnungen hierher ziehen')).toHaveCount(0)
  await page.getByRole('link', { name: /EW-88213/ }).click()
  await expect(page.getByRole('heading', { name: 'Verlauf' })).toBeVisible()
  await expect(page.getByRole('textbox')).toHaveCount(0)
})

test('Dublette wird gesperrt und lässt sich ablehnen', async ({ page }) => {
  await startDemo(page)
  await page.getByRole('button', { name: /Doppelte Rechnung/ }).click()
  await expect(page.getByText(/Diese Rechnung haben Sie schon am/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Zur Freigabe geben' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Erste Rechnung öffnen' })).toBeVisible()
  await page.getByRole('button', { name: 'Als Dublette ablehnen' }).click()
  await expect(page.getByLabel('Grund')).toHaveValue('Dublette')
  await page.getByRole('button', { name: 'Ablehnen', exact: true }).click()
  await expect(page.getByText('Abgelehnt', { exact: true }).first()).toBeVisible()
  await expect(page.getByText(/haben Sie schon am/)).toHaveCount(0)
})

test('Geänderte IBAN wird deutlich gewarnt', async ({ page }) => {
  await startDemo(page)
  await page.getByRole('button', { name: /Geänderte IBAN/ }).click()
  await expect(page.getByText('Die IBAN weicht von der bekannten Bankverbindung des Lieferanten ab.')).toBeVisible()
  await expect(page.getByText(/Freigeben müssen zwei Personen/)).toBeVisible()
  await page.getByRole('button', { name: 'Im Beleg zeigen' }).click()
  await expect(page.getByLabel('IBAN')).toBeFocused()
})
