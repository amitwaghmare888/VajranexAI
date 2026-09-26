import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData, expectOk } from '@/shared/api/problem'

import type { SignInValues, SignUpValues } from './schemas'
import type { Account } from './types'

const HTTP_UNAUTHORIZED = 401

export const authKeys = {
  me: ['auth', 'me'] as const,
}

/**
 * Current account, or `null` when there is no valid session (after one silent refresh).
 * Rejects only for unexpected failures (API down, 5xx).
 */
export async function fetchMe(signal?: AbortSignal): Promise<Account | null> {
  const result = await apiClient.GET('/api/v1/auth/me', { signal })
  if (result.response.status === HTTP_UNAUTHORIZED) return null
  return expectData(result)
}

/** Auth state for the whole app. `data === null` means signed out. */
export function useMe() {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: ({ signal }) => fetchMe(signal),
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
