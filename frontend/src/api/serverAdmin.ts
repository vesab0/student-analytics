import { request } from './client'
import type { ImportRun, Question, User } from './types'

export const listUsers = () => request<User[]>('/admin/users')

export async function updateUser(id: number, patch: Partial<Pick<User, 'role' | 'is_active'>>) {
  await request(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(patch) })
}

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
  status: string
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
    stats: [['Students read', run.rows_read], ['Students saved', run.rows_saved], ['Students rejected', run.rows_rejected], ['Answers', run.answers_saved]],
    issues: run.issues.map((i) => ({ problem: i.problem, count: `${i.count.toLocaleString('en-GB')} ${i.unit}`, handling: i.handling })),
    rejected: run.rejected.map((r) => ({ row: r.row_number, reason: r.reason })),
    seconds: run.finished_at ? (Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000 : undefined,
  }))
}
