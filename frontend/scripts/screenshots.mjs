// Erzeugt die Bilder für das README aus der laufenden Anwendung.
// Aufruf: node scripts/screenshots.mjs (nach docker compose up)
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'

const base = process.env.BASE_URL ?? 'http://localhost:8090'
const folder = fileURLToPath(new URL('../../docs/screenshots/', import.meta.url))
mkdirSync(folder, { recursive: true })
const file = (name) => `${folder}${name}`

// Deutsche Sprache, damit auch Datumsfelder deutsch erscheinen.
const browser = await chromium.launch({ args: ['--lang=de-DE'] })
const desktop = await browser.newPage({ viewport: { width: 1360, height: 860 }, locale: 'de-DE', deviceScaleFactor: 1.5 })
await desktop.addInitScript(() => localStorage.setItem('klarbeleg-tour-angeboten', '1'))

await desktop.goto(`${base}/`)
await desktop.waitForTimeout(3500)
await desktop.screenshot({ path: file('startseite.png') })

await desktop.getByRole('button', { name: 'Demo starten' }).click()
await desktop.getByRole('heading', { name: /Guten Tag/ }).waitFor()
await desktop.waitForTimeout(500)
await desktop.screenshot({ path: file('uebersicht.png') })

await desktop.goto(`${base}/rechnungen`)
await desktop.getByRole('button', { name: /Geänderte IBAN/ }).click()
await desktop.getByText('Die IBAN weicht').waitFor()
await desktop.getByRole('button', { name: 'Im Beleg zeigen' }).click()
await desktop.waitForTimeout(800)
await desktop.evaluate(() => window.scrollTo(0, 0))
await desktop.screenshot({ path: file('pruefansicht.png') })

await desktop.getByRole('button', { name: 'Zur Freigabe geben' }).click()
await desktop.getByText('In Freigabe', { exact: true }).waitFor()
await desktop.goto(`${base}/postausgang`)
const link = await desktop.getByRole('link', { name: 'Link aus der Mail öffnen' }).first().getAttribute('href')

const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: 'de-DE', deviceScaleFactor: 2, isMobile: true })
await phone.goto(`${base}${link}`)
await phone.getByText('Freigabe für').waitFor()
await phone.waitForTimeout(500)
await phone.screenshot({ path: file('freigabe-handy.png') })

await browser.close()
