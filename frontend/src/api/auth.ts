import { request } from './client'
import type { Credentials, Token, User } from './types'

export const authApi = {
  acceptInvite: (token: string, password: string) =>
    request<User>('/auth/invite/accept', { method: 'POST', body: JSON.stringify({ token, password }) }),
  login: (c: Credentials) =>
    request<Token>('/auth/login', { method: 'POST', body: JSON.stringify(c) }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  me: () => request<User>('/auth/me'),
  users: () => request<User[]>('/auth/users'),
}
