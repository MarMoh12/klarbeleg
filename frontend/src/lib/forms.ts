/** Deutsche Eingabe wie "1.234,56" oder "1234.56" in das Format der API. */
export function parseAmount(text: string): string | null | undefined {
  const trimmed = text.trim().replace(/\s|€/g, '')
  if (trimmed === '') return null
  const normalized = trimmed.includes(',') ? trimmed.replace(/\./g, '').replace(',', '.') : trimmed
  return /^-?\d+(\.\d{1,2})?$/.test(normalized) ? normalized : undefined
}

export function amountInput(value: string | null | undefined): string {
  return value == null ? '' : value.replace('.', ',')
}
