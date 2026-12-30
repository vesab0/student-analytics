import { pisa } from './pisa'
import { read, write } from './store'
import { questionBank, requireRole } from './fakeCheckins'
import { ApiError } from '../api/client'
import type { ImportRun, User } from '../api/types'

export async function listUsers() {
  requireRole('admin')
  return read().users
}

export async function updateUser(id: number, patch: Partial<Pick<User, 'role' | 'is_active'>>) {
  const me = requireRole('admin')
  if (id === me.id) throw new ApiError(409, 'You cannot change your own account')
  write((db) => {
    const user = db.users.find((u) => u.id === id)
    if (!user) throw new ApiError(404, 'User not found')
    Object.assign(user, patch)
  })
}

export async function listQuestions() {
  requireRole('admin')
  return questionBank(read())
}

export async function updateQuestion(code: string, patch: { text?: string; active?: boolean }) {
  requireRole('admin')
  if (patch.text !== undefined && !patch.text.trim()) throw new ApiError(422, 'The question text cannot be empty')
  write((db) => void (db.questions[code] = { ...db.questions[code], ...patch }))
}

const n = (x: number) => x.toLocaleString('en-GB')
const q = pisa.quality

const fullRun: ImportRun = {
  id: 1,
  label: 'PISA 2025 student file',
  is_test: false,
  status: 'done',
  stats: [['Students read', pisa.students], ['Students rejected', 0], ['Countries and economies', pisa.countries], ['Answers', q.answers]],
  issues: [
    { problem: 'Question left blank', count: `${n(q.blank)} answers`, handling: 'Left out of that question’s share' },
    { problem: 'No answer to any of our 24 questions', count: `${n(q.noAnswers)} students`, handling: 'Test score kept, left out of the answers' },
    { problem: 'No school ID', count: `${n(q.noSchool)} students`, handling: 'Used for averages, left out of model training' },
    { problem: 'No maths score', count: `${n(q.noMaths)} students`, handling: 'Answers kept, left out of score calculations' },
    { problem: 'Replay school', count: `${pisa.replay.length} students`, handling: 'Left out of the world and Kosovo shares, so it isn’t compared with itself' },
  ],
  rejected: [],
}

const testRun: ImportRun = {
  id: 2,
  label: 'Test file with deliberate errors',
  is_test: true,
  status: 'done',
  stats: [['Students read', 10], ['Students rejected', 3]],
  issues: [],
  rejected: [
    { row: 3, reason: 'Student ID already used in row 2' },
    { row: 6, reason: 'Answer 9 does not exist for ST062Q02TA' },
    { row: 9, reason: 'Weight -1.2 is not above 0' },
  ],
}

export async function listImportRuns() {
  requireRole('admin')
  return [fullRun, testRun]
}
