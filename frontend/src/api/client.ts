const BASE = '/api'
const TOKEN_KEY = 'access_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const OFFLINE = 'Could not reach the server. Check your internet connection and try again.'

export const fallbackMessage = (status: number) =>
  status >= 500 ? 'The server had a problem. Try again in a moment.' : 'Something went wrong. Try again.'

let refreshing: Promise<boolean> | null = null

// Swaps the refresh cookie for a new access token. Requests that fail together share one call.
export function refreshSession() {
  refreshing ??= fetch(`${BASE}/auth/refresh`, { method: 'POST' })
    .catch(() => {
      throw new ApiError(0, OFFLINE)
    })
    .then(async (res) => {
      if (res.ok) tokenStore.set((await res.json()).access_token)
      else if (res.status === 401) endSession()
      return res.ok
    })
    .finally(() => (refreshing = null))
  return refreshing
}

function endSession() {
  tokenStore.clear()
  if (location.pathname !== '/login') location.assign('/login')
}

// A 401 from these is about what was sent, not about an expired login.
const NO_REFRESH = ['/auth/login', '/auth/invite/accept']

export async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const res = await fetch(`${BASE}${path}`, { ...init, headers }).catch(() => {
    throw new ApiError(0, OFFLINE)
  })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg?.replace(/^Value error, /, '') : body?.detail
    if (res.status === 401 && !NO_REFRESH.includes(path)) {
      if (!retry) endSession()
      else if (await refreshSession()) return request<T>(path, init, false)
    }
    throw new ApiError(res.status, typeof detail === 'string' ? detail : fallbackMessage(res.status))
  }
  return res.status === 202 || res.status === 204 ? (undefined as T) : res.json()
}
