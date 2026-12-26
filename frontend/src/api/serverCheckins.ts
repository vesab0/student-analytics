// The backend identifies questions by number, the pages by PISA code. This file translates.
import type * as fake from '../demo/fakeCheckins'
import { META } from '../demo/pisa'
import { request } from './client'
import type { ActionPlan, Answers, Checkin, CheckinDetail, CheckinStatus, ClassRoom, HelpRequest, Question } from './types'

const send = <T = void>(method: string, path: string, body?: unknown) =>
  request<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) })

interface ServerQuestion {
  id: number
  pisa_code: string
  topic: string
  text: string
  active: boolean
  options: { code: number; label: string }[]
}

interface ServerCheckin {
  id: number
  class_id: number
  class_name: string
  title: string
  status: CheckinStatus
  public_token: string
  created_at: string
  question_ids: number[]
  received: number
}

interface ServerClass {
  id: number
  name: string
  size: number
  checkins: number
}

interface ServerPlan {
  id: number
  checkin_id: number
  question_id: number | null
  text: string
  goal: number | null
  due_date: string
  status: 'open' | 'done'
}

// A question's number and code never change, so they are only fetched again when one is missing
let known: ServerQuestion[] = []
const fetchQuestions = async () => (known = await request<ServerQuestion[]>('/teacher/questions?include_inactive=true'))

async function codesOf(ids: number[]) {
  if (ids.some((id) => !known.find((q) => q.id === id))) await fetchQuestions()
  return ids.map((id) => known.find((q) => q.id === id)!.pisa_code)
}

async function idsOf(codes: string[]) {
  if (codes.some((code) => !known.find((q) => q.pisa_code === code))) await fetchQuestions()
  return codes.map((code) => {
    const found = known.find((q) => q.pisa_code === code)
    if (!found) throw new Error(`Question ${code} is not in the question bank`)
    return found.id
  })
}

export async function listQuestions(): Promise<Question[]> {
  return (await fetchQuestions()).map((q) => ({ code: q.pisa_code, topic: q.topic, text: q.text, active: q.active, options: q.options }))
}

export async function listClasses() {
  return (await request<ServerClass[]>('/teacher/classes')).map((c) => ({ ...c, teacher_id: 0 }))
}

export async function saveClass(input: Pick<ClassRoom, 'name' | 'size'>, id?: number) {
  await send(id === undefined ? 'POST' : 'PUT', `/teacher/classes${id === undefined ? '' : `/${id}`}`, input)
}

export const deleteClass = (id: number) => send('DELETE', `/teacher/classes/${id}`)

async function toCheckin(c: ServerCheckin) {
  return {
    id: c.id, class_id: c.class_id, title: c.title, status: c.status, token: c.public_token,
    created_at: c.created_at, questions: await codesOf(c.question_ids),
  }
}

export async function listCheckins(): Promise<{ checkin: Checkin; classroom: ClassRoom; received: number }[]> {
  const [checkins, classes] = await Promise.all([request<ServerCheckin[]>('/teacher/checkins'), listClasses()])
  return Promise.all(checkins.map(async (c) => ({
    checkin: await toCheckin(c),
    classroom: classes.find((room) => room.id === c.class_id)!,
    received: c.received,
  })))
}

export async function getCheckin(id: number): Promise<CheckinDetail> {
  const [found, classes] = await Promise.all([request<ServerCheckin>(`/teacher/checkins/${id}`), listClasses()])
  return {
    checkin: await toCheckin(found),
    classroom: classes.find((room) => room.id === found.class_id)!,
    received: found.received,
    // The backend has no results endpoint yet, and no queue: answers are saved as they arrive
    report: null,
    waiting: 0,
    rejected: [],
    sources: [],
    consumerPaused: false,
    replay: { sent: 0, total: 0, matches: null },
  }
}

export async function saveCheckin(input: { title: string; class_id: number; questions: string[] }, id?: number): Promise<number> {
  const body = { title: input.title, class_id: input.class_id, question_ids: await idsOf(input.questions) }
  const saved = await send<ServerCheckin>(id === undefined ? 'POST' : 'PUT', `/teacher/checkins${id === undefined ? '' : `/${id}`}`, body)
  return saved.id
}

export const setCheckinStatus = (id: number, status: 'open' | 'closed') =>
  send('POST', `/teacher/checkins/${id}/${status === 'open' ? 'open' : 'close'}`)

export const deleteCheckin = (id: number) => send('DELETE', `/teacher/checkins/${id}`)

export async function listPlans(checkinId?: number) {
  const mine = (await listCheckins()).filter((c) => checkinId === undefined || c.checkin.id === checkinId)
  const perCheckin = await Promise.all(mine.map(async ({ checkin, classroom }) => {
    const plans = await request<ServerPlan[]>(`/teacher/checkins/${checkin.id}/plans`)
    return Promise.all(plans.map(async ({ question_id, ...rest }) => {
      const question = question_id === null ? null : (await codesOf([question_id]))[0]
      const plan: ActionPlan = { ...rest, question }
      // Progress towards a goal needs results, which the backend does not calculate yet
      const progress = null as { start: number; latest: { title: string; pct: number; reached: boolean; unsure: boolean } | null } | null
      return { plan, title: checkin.title, classroom: classroom.name, about: question && META[question]?.measure, progress }
    }))
  }))
  return perCheckin.flat()
}

export async function savePlan(checkinId: number, input: Pick<ActionPlan, 'text' | 'due_date' | 'question' | 'goal'>, id?: number) {
  const { question, ...rest } = input
  const body = { ...rest, question_id: question === null ? null : (await idsOf([question]))[0] }
  await send(id === undefined ? 'POST' : 'PUT', id === undefined ? `/teacher/checkins/${checkinId}/plans` : `/teacher/plans/${id}`, body)
}

export const setPlanStatus = (id: number, status: ActionPlan['status']) => send('PATCH', `/teacher/plans/${id}`, { status })

export const deletePlan = (id: number) => send('DELETE', `/teacher/plans/${id}`)

interface ServerHelp {
  id: string
  class_id: number
  class_name: string
  name: string
  topic: string
  message: string | null
  requested_on: string
  status: HelpRequest['status']
}

export async function listHelp() {
  const found = await request<ServerHelp[]>('/teacher/help')
  const count = (status: HelpRequest['status']) => found.filter((h) => h.status === status).length
  const requests = found.map((h) => ({
    request: { id: h.id, class_id: h.class_id, name: h.name, topic: h.topic, message: h.message ?? '', date: h.requested_on, status: h.status },
    classroom: h.class_name,
  })) as { request: HelpRequest; classroom: string }[] | null
  return { counts: { new: count('new'), talked: count('talked'), done: count('done') }, requests }
}

export const setHelpStatus = (id: HelpRequest['id'], status: HelpRequest['status']) => send('PATCH', `/teacher/help/${id}`, { status })

export const deleteHelp = (id: HelpRequest['id']) => send('DELETE', `/teacher/help/${id}`)

// ---------- students: the link's token is the only key ----------

interface ServerSurvey {
  title: string
  open: boolean
  questions: { id: number; topic: string; text: string; options: { code: number; label: string }[]; world: Record<string, number> | null }[]
}

export async function getSurvey(token: string) {
  const survey = await request<ServerSurvey>(`/public/survey/${encodeURIComponent(token)}`)
  // Students get no PISA codes, so here the question number stands in for the code
  return {
    title: survey.title,
    open: survey.open,
    questions: survey.questions.map((q): Question => ({ code: String(q.id), topic: q.topic, text: q.text, options: q.options, active: true })),
    world: Object.fromEntries(survey.questions.map((q) => [String(q.id), q.world ?? {}])) as Record<string, Record<number, number>>,
  }
}

export const submitAnswers = (token: string, id: string, answers: Answers) =>
  send('POST', `/public/survey/${encodeURIComponent(token)}/answers`, { id, answers })

export const requestHelp = (token: string, input: Pick<HelpRequest, 'name' | 'topic' | 'message'>) =>
  send('POST', `/public/survey/${encodeURIComponent(token)}/help`, input)

export const getFollowUp = (token: string) =>
  request<{ open: boolean; ask: string; options: string[] }>(`/public/follow-up/${encodeURIComponent(token)}`)

export const answerFollowUp = (token: string, id: string, option: number) =>
  send('POST', `/public/follow-up/${encodeURIComponent(token)}/answers`, { id, option })

// Teacher follow-ups and "What if" have no endpoints yet. Their cards need a report, so they are never shown.
const missing = () => Promise.reject(new Error('This is not connected to the backend yet'))
export const listFollowUps: typeof fake.listFollowUps = missing
export const askFollowUp: typeof fake.askFollowUp = missing
export const closeFollowUp: typeof fake.closeFollowUp = missing
export const deleteFollowUp: typeof fake.deleteFollowUp = missing
export const addMadeUpFollowUpAnswers: typeof fake.addMadeUpFollowUpAnswers = missing
export const whatIf: typeof fake.whatIf = missing
