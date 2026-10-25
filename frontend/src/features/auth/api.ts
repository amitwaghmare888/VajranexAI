import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient, refreshSession } from '@/shared/api/client'
import { expectData, expectOk } from '@/shared/api/problem'

import type { ChangePasswordValues, SignInValues, SignUpValues } from './schemas'
import type { Account } from './types'

export const authKeys = {
  me: ['auth', 'me'] as const,
}

/**
 * Current account, or `null` when signed out. Uses `GET /auth/session`, which answers with 200
 * either way, so a signed-out visit makes no failing requests. When the access token has
 * expired but a refresh cookie exists (`can_refresh`), refreshes once and asks again.
 * Rejects only for unexpected failures (API down, 5xx).
 */
export async function fetchSession(signal?: AbortSignal): Promise<Account | null> {
  const load = async () => expectData(await apiClient.GET('/api/v1/auth/session', { signal }))
  let session = await load()
  if (!session.authenticated && session.can_refresh && (await refreshSession())) {
    session = await load()
  }
  return session.authenticated ? (session.account ?? null) : null
}

/** Auth state for the whole app. `data === null` means signed out. */
export function useMe() {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: ({ signal }) => fetchSession(signal),
    retry: false,
    staleTime: Infinity, // changes only through the auth mutations below
  })
}

export function useSignIn() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (values: SignInValues): Promise<Account> => {
      return expectData(await apiClient.POST('/api/v1/auth/login', { body: values }))
    },
    onSuccess: (account) => {
      queryClient.setQueryData(authKeys.me, account)
    },
  })
}

export function useSignUp() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (values: SignUpValues): Promise<Account> => {
      const result = await apiClient.POST('/api/v1/auth/signup', {
        body: {
          name: values.name,
          email: values.email,
          password: values.password,
          workspace_name: values.workspaceName,
        },
      })
      return expectData(result)
    },
    onSuccess: (account) => {
      queryClient.setQueryData(authKeys.me, account)
    },
  })
}

/** Sign out, then drop every cached query so no workspace data outlives the session. */
export function useSignOut() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (): Promise<void> => {
      expectOk(await apiClient.POST('/api/v1/auth/logout'))
    },
    onSuccess: () => {
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' })
      queryClient.setQueryData(authKeys.me, null)
    },
  })
}

/**
 * Change the caller's password. The server signs out every other session and renews this
 * one's cookies, so the account stays signed in here.
 */
export function useChangePassword() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (values: ChangePasswordValues): Promise<Account> =>
      expectData(
        await apiClient.POST('/api/v1/auth/password', {
          body: { current_password: values.currentPassword, new_password: values.newPassword },
        }),
      ),
    onSuccess: (account) => {
      queryClient.setQueryData(authKeys.me, account)
    },
  })
}
