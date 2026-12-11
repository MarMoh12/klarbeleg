import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, type Schemas, type Session, unwrap } from './client'
import type { paths } from './schema'

type InvoiceQuery = NonNullable<paths['/api/invoices/']['get']['parameters']['query']>
export type InvoiceFilter = NonNullable<InvoiceQuery['filter']>

const SESSION_KEY = ['session']

export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: () => unwrap(api.GET('/api/session/')),
    staleTime: 5 * 60_000,
  })
}

/** Übernimmt eine neue Anmeldung und lädt alle Daten aus deren Sicht neu. */
function useSessionMutation<T = void>(mutationFn: (input: T) => Promise<Session>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    // Nicht auf das Neuladen warten: Sonst käme ein Seitenwechsel erst, wenn schon weitergeklickt ist.
    onSuccess: (session) => {
      client.setQueryData(SESSION_KEY, session)
      void client.resetQueries({ predicate: (query) => query.queryKey[0] !== SESSION_KEY[0] })
    },
  })
}

export const useStartDemo = () => useSessionMutation(() => unwrap(api.POST('/api/demo/start/')))
export const useResetDemo = () => useSessionMutation(() => unwrap(api.POST('/api/demo/reset/')))
export const useLogout = () => useSessionMutation(() => unwrap(api.POST('/api/session/logout/')))
export const useSwitchUser = () =>
  useSessionMutation((user_id: string) =>
    unwrap(api.POST('/api/demo/switch-user/', { body: { user_id } })),
  )
export const useLogin = () =>
  useSessionMutation((body: Schemas['LoginRequest']) =>
    unwrap(api.POST('/api/session/login/', { body })),
  )

export function useOverview() {
  return useQuery({
    queryKey: ['overview'],
    queryFn: () => unwrap(api.GET('/api/overview/')),
  })
}

export function useInvoices(query: InvoiceQuery) {
  return useQuery({
    queryKey: ['invoices', query],
    queryFn: () => unwrap(api.GET('/api/invoices/', { params: { query } })),
    placeholderData: keepPreviousData,
  })
}

export function useInvoice(id: string) {
  return useQuery({
    queryKey: ['invoice', id],
    queryFn: () => unwrap(api.GET('/api/invoices/{id}/', { params: { path: { id } } })),
  })
}

export function useSuppliers() {
  return useQuery({
    queryKey: ['suppliers'],
    queryFn: () => unwrap(api.GET('/api/suppliers/')),
  })
}

export function useUsers() {
  return useQuery({ queryKey: ['users'], queryFn: () => unwrap(api.GET('/api/users/')) })
}

function useUserMutation<T>(mutationFn: (input: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ['users'] }),
        client.invalidateQueries({ queryKey: SESSION_KEY }),
      ]),
  })
}

export const useCreateUser = () =>
  useUserMutation((body: Schemas['ManagedUserRequest']) =>
    unwrap(api.POST('/api/users/', { body })),
  )

export const useUpdateUser = () =>
  useUserMutation(({ id, ...body }: Schemas['PatchedManagedUserRequest'] & { id: string }) =>
    unwrap(api.PATCH('/api/users/{id}/', { params: { path: { id } }, body })),
  )
