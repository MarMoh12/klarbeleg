import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, ApiError, type Schemas, unwrap } from './client'

export type InvoiceDetail = Schemas['InvoiceDetail']
export type FieldInfo = Schemas['FieldInfo']
export type InvoiceChanges = Schemas['PatchedInvoiceUpdateRequest']
export type SampleKey = Schemas['SampleRequest']['key']

const READING = new Set(['received', 'reading'])

export function useInvoice(id: string) {
  return useQuery({
    queryKey: ['invoice', id],
    queryFn: () => unwrap(api.GET('/api/invoices/{id}/', { params: { path: { id } } })),
    // Solange die Rechnung gelesen wird, jede Sekunde nachsehen.
    refetchInterval: (query) => (READING.has(query.state.data?.status ?? '') ? 1000 : false),
  })
}

export function useCostCenters() {
  return useQuery({
    queryKey: ['cost-centers'],
    queryFn: () => unwrap(api.GET('/api/cost-centers/')),
    staleTime: 10 * 60_000,
  })
}

export function useAccounts() {
  return useQuery({
    queryKey: ['accounts'],
    queryFn: () => unwrap(api.GET('/api/accounts/')),
    staleTime: 10 * 60_000,
  })
}

/** Nach einer Änderung zeigt die Detailansicht sofort den neuen Stand, Listen laden neu. */
function useInvoiceMutation<T>(mutationFn: (input: T) => Promise<InvoiceDetail>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (invoice) => {
      client.setQueryData(['invoice', invoice.id], invoice)
      void client.invalidateQueries({ queryKey: ['invoices'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
      void client.invalidateQueries({ queryKey: ['suppliers'] })
    },
  })
}

export const useUpdateInvoice = (id: string) =>
  useInvoiceMutation((body: InvoiceChanges) =>
    unwrap(api.PATCH('/api/invoices/{id}/', { params: { path: { id } }, body })),
  )

export const useSubmitInvoice = (id: string) =>
  useInvoiceMutation(() =>
    unwrap(api.POST('/api/invoices/{id}/submit/', { params: { path: { id } } })),
  )

export const useRejectInvoice = (id: string) =>
  useInvoiceMutation((reason: string) =>
    unwrap(api.POST('/api/invoices/{id}/reject/', { params: { path: { id } }, body: { reason } })),
  )

export const useSample = () =>
  useInvoiceMutation((key: SampleKey) =>
    unwrap(api.POST('/api/invoices/sample/', { body: { key } })),
  )

export type UploadResult = Schemas['UploadResult']

export function useUpload() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (files: File[]): Promise<UploadResult[]> => {
      const body = new FormData()
      for (const file of files) body.append('files', file)
      const token = /(?:^|; )csrftoken=([^;]+)/.exec(document.cookie)?.[1] ?? ''
      let response: Response
      try {
        response = await fetch('/api/invoices/upload/', {
          method: 'POST',
          body,
          headers: { 'X-CSRFToken': token },
        })
      } catch {
        throw new Error('Keine Verbindung. Bitte prüfen Sie Ihr Internet und versuchen Sie es erneut.')
      }
      const data: unknown = await response.json().catch(() => ({}))
      if (!response.ok) {
        const detail = (data as { detail?: string }).detail
        throw new ApiError(
          detail ?? 'Das Hochladen hat nicht geklappt. Bitte versuchen Sie es erneut.',
          response.status,
        )
      }
      return data as UploadResult[]
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['invoices'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}
