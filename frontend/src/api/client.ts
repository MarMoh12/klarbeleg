import createClient, { type Middleware } from 'openapi-fetch'

import type { components, paths } from './schema'

export type Schemas = components['schemas']
export type Session = Schemas['Session']
export type InvoiceListItem = Schemas['InvoiceList']
export type InvoiceStatus = Schemas['InvoiceStatusEnum']
export type Role = Schemas['RoleEnum']

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** Meldungen je Formularfeld. */
    readonly fields: Record<string, string> = {},
  ) {
    super(message)
  }
}

const csrf: Middleware = {
  onRequest({ request }) {
    const token = /(?:^|; )csrftoken=([^;]+)/.exec(document.cookie)?.[1]
    if (token) request.headers.set('X-CSRFToken', token)
    return request
  },
}

export const api = createClient<paths>({ baseUrl: '/' })
api.use(csrf)

interface Result<T> {
  data?: T
  error?: unknown
  response: Response
}

/** Liefert die Daten einer Antwort oder wirft einen Fehler mit verständlicher Meldung. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  let result: Result<T>
  try {
    result = await request
  } catch {
    throw new Error('Keine Verbindung. Bitte prüfen Sie Ihr Internet und versuchen Sie es erneut.')
  }
  if (result.response.ok) return result.data as T
  throw toApiError(result.error, result.response.status)
}

function toApiError(body: unknown, status: number): ApiError {
  const fields: Record<string, string> = {}
  if (body && typeof body === 'object') {
    for (const [key, value] of Object.entries(body)) {
      fields[key] = Array.isArray(value) ? value.join(' ') : String(value)
    }
  }
  if (status === 429) {
    return new ApiError('Das waren viele Anfragen auf einmal. Bitte warten Sie einen Moment.', status)
  }
  const message =
    fields['detail'] ??
    (status === 400
      ? 'Bitte prüfen Sie die markierten Angaben.'
      : 'Das hat nicht geklappt. Bitte versuchen Sie es in einer Minute erneut.')
  return new ApiError(message, status, fields)
}
