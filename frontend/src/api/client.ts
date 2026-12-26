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

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const res = await fetch(`${BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    // Validation errors arrive as a list, the others as a sentence
    const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg?.replace(/^Value error, /, '') : body?.detail
    // The login ran out or the account was switched off
    if (res.status === 401 && token) {
      tokenStore.clear()
      location.assign('/login')
    }
    throw new ApiError(res.status, typeof detail === 'string' ? detail : res.statusText)
  }
  // 202: the answers are on the queue, there is nothing to read
  return res.status === 202 || res.status === 204 ? (undefined as T) : res.json()
}
