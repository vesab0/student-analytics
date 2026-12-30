export type Role = 'teacher' | 'admin' | (string & {})

export interface User {
  id: number
  email: string
  role: Role
  is_active: boolean
  created_at: string
}

export interface Token {
  access_token: string
  token_type: string
  expires_in: number
}

export interface Credentials {
  email: string
  password: string
}

export interface ClassRoom {
  id: number
  teacher_id: number
  name: string
  size: number
}

export type CheckinStatus = 'draft' | 'open' | 'closed'

export interface Checkin {
  id: number
  class_id: number
  title: string
  status: CheckinStatus
  token: string
  questions: string[]
  created_at: string
}

export type Answers = Record<string, number>
export type Origin = 'live' | 'replay' | 'sample'

export interface Submission {
  id: string
  checkin_id: number
  source: Origin
  answers: Answers
}

export interface Rejected {
  submission_id: string
  checkin_id: number
  reason: string
}

export interface ActionPlan {
  id: number
  checkin_id: number
  question: string | null
  text: string
  goal: number | null
  due_date: string
  status: 'open' | 'done'
  note: string
}

export type FocusKey = 'skipping' | 'lateness' | 'phones'

export interface Wording {
  ask: string
  suggestions: string[]
}

export interface FollowUp {
  id: number
  checkin_id: number
  focus: FocusKey | null
  ask: string
  suggestions: string[]
  token: string
  status: 'open' | 'closed'
}

export interface HelpRequest {
  id: number | string
  class_id: number
  name: string
  topic: string
  message: string
  date: string
  status: 'new' | 'talked' | 'done'
  note: string
}

export interface Question {
  code: string
  topic: string
  text: string
  options: { code: number; label: string }[]
  active: boolean
}

export type Verdict = 'worse' | 'better' | 'different' | 'same' | 'few'

export interface QuestionResult {
  code: string
  topic: string
  measure: string
  answered: number
  share: number
  low: number
  high: number
  world: number
  kosovo: number
  previous: number | null
  verdict: Verdict
  options: { label: string; count: number; world: number }[]
}

export interface Report {
  results: QuestionResult[]
  risk: { share: number; drivers: string[] } | null
  profiles: { name: string; text: string; share: number; world: number }[] | null
  previousTitle: string | null
}

export interface CheckinDetail {
  checkin: Checkin
  classroom: ClassRoom
  received: number
  waiting: number
  rejected: Rejected[]
  sources: Origin[]
  consumerPaused: boolean
  replay: { sent: number; total: number; matches: boolean | null }
  report: Report | null
  unavailable?: string
}

export interface ImportRun {
  id: number
  label: string
  is_test: boolean
  status: 'queued' | 'running' | 'done' | 'failed'
  error?: string
  stats: [label: string, value: number][]
  issues: { problem: string; count: string; handling: string }[]
  rejected: { row: number; reason: string }[]
  seconds?: number
}
