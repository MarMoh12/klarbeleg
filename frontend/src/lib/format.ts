const money = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })
const day = new Intl.DateTimeFormat('de-DE', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  timeZone: 'Europe/Berlin',
})
const moment = new Intl.DateTimeFormat('de-DE', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Europe/Berlin',
})
const number = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 3 })

/** Kennzeichnet fehlende Werte, ohne eine leere Stelle zu hinterlassen. */
const MISSING = 'fehlt'

export const formatMoney = (value: string | number | null | undefined) =>
  value == null ? MISSING : money.format(Number(value))

export const formatNumber = (value: string) => number.format(Number(value))

/** Reine Datumsangaben (2030-03-15) gelten mittags, damit keine Zeitzone den Tag verschiebt. */
export const parseDay = (value: string) => new Date(`${value}T12:00:00`)

export const formatDay = (value: string | null | undefined) =>
  value ? day.format(parseDay(value)) : MISSING

export const formatMoment = (value: string) => moment.format(new Date(value))

export const formatIban = (value: string) => value.replace(/(.{4})/g, '$1 ').trim() || MISSING

export const plural = (count: number, one: string, many: string) =>
  `${count} ${count === 1 ? one : many}`
