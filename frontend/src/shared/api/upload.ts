import { CSRF_HEADER } from './auth-fetch'
import { apiOrigin, csrfToken, refreshSession } from './client'
import { apiErrorFromBody } from './problem'

const HTTP_UNAUTHORIZED = 401
const HTTP_FORBIDDEN = 403

/**
 * POST one file as multipart `file` with upload progress (fetch cannot report it), sending the
 * session cookies and the CSRF token. A 401 refreshes the session once and retries; a CSRF
 * rejection refetches the token once and retries.
 *
 * @param path API path, e.g. `/api/v1/cases/{id}/evidence/files`.
 * @param onProgress Share of the bytes sent, 0 to 1.
 * @returns The parsed JSON body and status. Throws `ApiError` for HTTP errors and `Error` for
 *   network failures or aborts.
 */
export async function uploadFile(
  path: string,
  file: File,
  onProgress: (share: number) => void,
  signal?: AbortSignal,
): Promise<{ status: number; body: unknown }> {
  let refreshed = false
  let newToken = false
  for (;;) {
    const { status, body } = await send(path, file, await csrfToken(newToken), onProgress, signal)
    if (status === HTTP_UNAUTHORIZED && !refreshed) {
      refreshed = true
      if (await refreshSession()) continue
    }
    if (status === HTTP_FORBIDDEN && !newToken && isCsrfFailure(body)) {
      newToken = true
      continue
    }
    if (status >= 400) throw apiErrorFromBody(status, body)
    return { status, body }
  }
}

function send(
  path: string,
  file: File,
  token: string,
  onProgress: (share: number) => void,
  signal?: AbortSignal,
): Promise<{ status: number; body: unknown }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${apiOrigin}${path}`)
    xhr.withCredentials = true
    xhr.setRequestHeader(CSRF_HEADER, token)
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total)
    }
    xhr.onload = () => {
      resolve({ status: xhr.status, body: parseJson(xhr.responseText) })
    }
    xhr.onerror = () => {
      reject(new Error('Network error while uploading'))
    }
    xhr.onabort = () => {
      reject(new Error('Upload cancelled'))
    }
    signal?.addEventListener('abort', () => {
      xhr.abort()
    })
    const form = new FormData()
    form.append('file', file, file.name)
    xhr.send(form)
  })
}

function parseJson(text: string): unknown {
  try {
    return JSON.parse(text) as unknown
  } catch {
    return undefined
  }
}

function isCsrfFailure(body: unknown): boolean {
  return typeof body === 'object' && body !== null && 'code' in body && body.code === 'csrf_failed'
}
