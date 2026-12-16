import type { Account } from './types'

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}
export type Session = { access_token: string; account: Account }
let accessToken: string | undefined
let refreshRequest: Promise<Session | null> | undefined
const authChange = new EventTarget()

export function setSession(session: Session | null) {
  accessToken = session?.access_token
  authChange.dispatchEvent(new CustomEvent('session', { detail: session?.account ?? null }))
}

export function watchSession(listener: (account: Account | null) => void) {
  const eventListener = (event: Event) => listener((event as CustomEvent<Account | null>).detail)
  authChange.addEventListener('session', eventListener)
  return () => authChange.removeEventListener('session', eventListener)
}

async function send(path: string, options: RequestInit) {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (accessToken) headers.set('Authorization', 'Bearer ' + accessToken)
  let result: Response
  try {
    result = await fetch('/api/v1' + path, { ...options, headers, credentials: 'same-origin' })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'ShipScale is temporarily unreachable. Please try again.')
  }
  return result
}

export function restoreSession(): Promise<Session | null> {
  if (!refreshRequest) {
    const rotate = async () => {
      const oldToken = accessToken
      const result = await send('/auth/refresh', { method: 'POST' })
      if (result.status === 401) {
        if (accessToken === oldToken) setSession(null)
        return null
      }
      if (!result.ok) throw new ApiError(result.status, 'Could not restore your session. Please try again.')
      const session: Session = await result.json()
      if (accessToken === oldToken) setSession(session)
      return session
    }
    refreshRequest = (async () => navigator.locks ? await navigator.locks.request('shipscale-refresh', rotate) : await rotate())()
      .finally(() => { refreshRequest = undefined })
  }
  return refreshRequest
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const sentToken = accessToken
  let result = await send(path, options)
  if (result.status === 401 && sentToken && !path.startsWith('/auth/')) {
    if (accessToken !== sentToken || await restoreSession()) result = await send(path, options)
  }
  if (!result.ok) {
    const body = await result.json().catch(() => null)
    throw new ApiError(result.status, body?.error?.message ?? 'The request could not be completed.')
  }
  return result.status === 204 ? undefined as T : await result.json()
}

export const json = (method: string, body?: unknown, key?: string): RequestInit => ({
  method, body: body === undefined ? undefined : JSON.stringify(body),
  headers: key ? { 'Idempotency-Key': key } : undefined,
})
