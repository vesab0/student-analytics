import type { ActionPlan, Answers, Checkin, ClassRoom, FollowUp, HelpRequest, Rejected, Submission, User } from '../api/types'
import { pisa } from './pisa'

interface Db {
  users: User[]
  classes: ClassRoom[]
  checkins: Checkin[]
  submissions: Submission[]
  queue: Submission[]
  rejected: Rejected[]
  plans: ActionPlan[]
  followUps: FollowUp[]
  followUpAnswers: { id: string; followup_id: number; text: string; source: 'live' | 'sample' }[]
  help: HelpRequest[]
  questions: Record<string, { text?: string; active?: boolean }>
  consumerPaused: boolean
  nextId: number
}

const KEY = 'checkin-demo-v4'
const ME = 'checkin-demo-user'
const VIEWING = 'checkin-demo-viewing'

export const newToken = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('')

const daysFromNow = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10)

function madeUpAnswers(checkin: Checkin, count: number): Submission[] {
  let seed = 7
  const random = () => {
    seed = (seed * 48271) % 2147483647
    return seed / 2147483647
  }
  return Array.from({ length: count }, (_, i) => {
    const answers: Answers = {}
    for (const code of checkin.questions) {
      const q = pisa.questions.find((x) => x.code === code)!
      let left = random() * 100
      const k = q.kosovo.findIndex((share) => (left -= share) <= 0)
      answers[code] = q.codes[k < 0 ? 0 : k]
    }
    return { id: `sample-${checkin.id}-${i}`, checkin_id: checkin.id, source: 'sample', answers }
  })
}

function seed(): Db {
  const user = (id: number, email: string, role: string): User => ({ id, email, role, is_active: true, created_at: daysFromNow(-70) })
  const earlier: Checkin = { id: 10, class_id: 1, title: 'October check-in', status: 'closed', token: newToken(), questions: pisa.template, created_at: daysFromNow(-60) }
  const ready: Checkin = { id: 11, class_id: 1, title: 'December check-in', status: 'draft', token: newToken(), questions: pisa.template, created_at: daysFromNow(0) }
  return {
    users: [user(1, 'arta@example.com', 'teacher'), user(2, 'blerim@example.com', 'teacher'), user(3, 'admin@example.com', 'admin')],
    classes: [
      { id: 1, teacher_id: 1, name: '10-A', size: 30 },
      { id: 2, teacher_id: 1, name: '11-B', size: 24 },
    ],
    checkins: [earlier, ready],
    submissions: madeUpAnswers(earlier, 26),
    queue: [],
    rejected: [],
    plans: [{ id: 20, checkin_id: 10, question: 'ST062Q02TA', text: 'Talk with the class about why lessons get skipped, then agree on one rule together.', goal: 28, due_date: daysFromNow(-30), status: 'done', note: '' }],
    followUps: [],
    followUpAnswers: [],
    help: [{ id: 30, class_id: 1, name: 'Dren (made up)', topic: 'Studying or catching up', message: 'I missed two weeks and I don’t understand the new maths topic.', date: daysFromNow(-58), status: 'talked', note: '' }],
    questions: {},
    consumerPaused: false,
    nextId: 100,
  }
}

export function read(): Db {
  const saved = localStorage.getItem(KEY)
  if (saved) return JSON.parse(saved)
  const fresh = seed()
  localStorage.setItem(KEY, JSON.stringify(fresh))
  return fresh
}

export function write<T>(change: (db: Db) => T): T {
  const db = read()
  const result = change(db)
  localStorage.setItem(KEY, JSON.stringify(db))
  return result
}

export function resetDemo() {
  localStorage.removeItem(KEY)
  sessionStorage.removeItem(ME)
  sessionStorage.removeItem(VIEWING)
}

export const session = {
  get: () => read().users.find((u) => u.is_active && String(u.id) === sessionStorage.getItem(ME)) ?? null,
  viewing: () => (session.get()?.role === 'admin' && read().users.find((u) => u.role === 'teacher' && String(u.id) === sessionStorage.getItem(VIEWING))) || null,
  view: (id: number | null) => (id === null ? sessionStorage.removeItem(VIEWING) : sessionStorage.setItem(VIEWING, String(id))),
  set: (id: number | null) => (id === null ? sessionStorage.removeItem(ME) : sessionStorage.setItem(ME, String(id))),
}
