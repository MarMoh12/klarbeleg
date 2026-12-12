import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, type Schemas, unwrap } from './client'

export type Decision = Schemas['DecisionRequest']['decision']
export type ApprovalLink = Schemas['ApprovalLink']
export type Mail = Schemas['Mail']

export function useMyApprovals() {
  return useQuery({ queryKey: ['approvals'], queryFn: () => unwrap(api.GET('/api/approvals/mine/')) })
}

export function useDecide(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { decision: Decision; comment: string }) =>
      unwrap(api.POST('/api/invoices/{id}/decide/', { params: { path: { id } }, body })),
    onSuccess: (invoice) => {
      client.setQueryData(['invoice', invoice.id], invoice)
      for (const key of ['approvals', 'invoices', 'overview', 'mails']) {
        void client.invalidateQueries({ queryKey: [key] })
      }
    },
  })
}

export function useApprovalLink(token: string) {
  return useQuery({
    queryKey: ['approval-link', token],
    queryFn: () => unwrap(api.GET('/api/approvals/link/{token}/', { params: { path: { token } } })),
    retry: false,
  })
}

export function useDecideByLink(token: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { decision: Decision; comment: string }) =>
      unwrap(api.POST('/api/approvals/link/{token}/', { params: { path: { token } }, body })),
    onSuccess: (data) => {
      client.setQueryData(['approval-link', token], data)
      void client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== 'approval-link' })
    },
  })
}

export function useMails() {
  return useQuery({
    queryKey: ['mails'],
    queryFn: () => unwrap(api.GET('/api/mails/')),
    // Gesendet oder nicht: der Postausgang zeigt den aktuellen Stand.
    refetchInterval: 5000,
  })
}

export function useRules() {
  return useQuery({ queryKey: ['rules'], queryFn: () => unwrap(api.GET('/api/approval-rules/')) })
}

export function useCreateRule() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['ApprovalRuleRequest']) => unwrap(api.POST('/api/approval-rules/', { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ['rules'] }),
  })
}

export function useDeleteRule() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => unwrap(api.DELETE('/api/approval-rules/{id}/', { params: { path: { id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ['rules'] }),
  })
}

export function useRequestCode() {
  return useMutation({
    mutationFn: (body: Schemas['EmailRequestRequest']) => unwrap(api.POST('/api/demo/email/', { body })),
  })
}

export function useConfirmCode() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['EmailConfirmRequest']) => unwrap(api.POST('/api/demo/email/confirm/', { body })),
    onSuccess: (session) => client.setQueryData(['session'], session),
  })
}
