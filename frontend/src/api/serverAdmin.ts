import { ApiError, fallbackMessage, refreshSession, request, tokenStore } from './client'
import type { ImportRun, Question, User } from './types'

export const listUsers = () => request<User[]>('/admin/users')

export async function updateUser(id: number, patch: Partial<Pick<User, 'role' | 'is_active'>>) {
  await request(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(patch) })
}

export const inviteUser = (email: string, role: User['role']) =>
  request<void>('/admin/invites', { method: 'POST', body: JSON.stringify({ email, role }) })

interface ServerQuestion extends Omit<Question, 'code'> {
  id: number
  pisa_code: string
}

const fetchQuestions = () => request<ServerQuestion[]>('/admin/questions')

export async function listQuestions(): Promise<Question[]> {
  return (await fetchQuestions()).map((q) => ({ code: q.pisa_code, topic: q.topic, text: q.text, active: q.active, options: q.options }))
}

export async function updateQuestion(code: string, patch: { text?: string; active?: boolean }) {
  const found = (await fetchQuestions()).find((q) => q.pisa_code === code)
  if (!found) throw new Error('Question not found')
  await request(`/admin/questions/${found.id}`, { method: 'PATCH', body: JSON.stringify(patch) })
}

interface ServerRun {
  id: number
  label: string
  is_test: boolean
  status: ImportRun['status']
  error: string | null
  started_at: string
  finished_at: string | null
  rows_read: number
  rows_saved: number
  rows_rejected: number
  answers_saved: number
  issues: { problem: string; count: number; unit: string; handling: string }[]
  rejected: { row_number: number; reason: string }[]
}

export async function listImportRuns(): Promise<ImportRun[]> {
  return (await request<ServerRun[]>('/admin/imports')).map((run) => ({
    id: run.id,
    label: run.status === 'done' ? run.label : `${run.label} (${run.status})`,
    is_test: run.is_test,
    status: run.status,
    error: run.error ?? undefined,
    stats: [['Students read', run.rows_read], ['Students saved', run.rows_saved], ['Students rejected', run.rows_rejected], ['Answers', run.answers_saved]],
    issues: run.issues.map((i) => ({ problem: i.problem, count: `${i.count.toLocaleString('en-GB')} ${i.unit}`, handling: i.handling })),
    rejected: run.rejected.map((r) => ({ row: r.row_number, reason: r.reason })),
    seconds: run.finished_at ? (Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000 : undefined,
  }))
}

export const startTestImport = () => request<void>('/admin/imports/test', { method: 'POST' })

// XMLHttpRequest, because fetch cannot report how much has been uploaded.
export async function uploadImport(file: File, onProgress: (percent: number) => void) {
  // XMLHttpRequest skips the retry in request(), so start with a fresh token.
  await refreshSession()
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `/api/admin/imports?filename=${encodeURIComponent(file.name)}`)
    xhr.setRequestHeader('Authorization', `Bearer ${tokenStore.get()}`)
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.floor((100 * e.loaded) / e.total))
    xhr.onerror = () => reject(new Error('The upload was interrupted. Check your internet connection and try again.'))
    xhr.onload = () => {
      if (xhr.status === 202) return resolve()
      let detail: unknown
      try {
        detail = JSON.parse(xhr.responseText).detail
      } catch {
        detail = undefined
      }
      reject(new ApiError(xhr.status, typeof detail === 'string' ? detail : fallbackMessage(xhr.status)))
    }
    xhr.send(file)
  })
}
