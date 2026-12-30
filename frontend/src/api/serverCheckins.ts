import type * as fake from '../demo/fakeCheckins'
import { META } from '../demo/pisa'
import { request } from './client'
import type { ActionPlan, Answers, Checkin, CheckinDetail, CheckinStatus, ClassRoom, FocusKey, FollowUp, HelpRequest, Question, Report, Wording } from './types'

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
  note: string
  progress: { start: number; latest: { title: string; pct: number; reached: boolean; unsure: boolean } | null } | null
}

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

interface ServerReport {
  report: (Omit<Report, 'previousTitle'> & { previous_title: string | null }) | null
  unavailable: string | null
  waiting: number
  rejected: string[]
  consumer_running: boolean
}

export async function getCheckin(id: number): Promise<CheckinDetail> {
  const [found, classes, { report, unavailable, waiting, rejected, consumer_running }] = await Promise.all([
    request<ServerCheckin>(`/teacher/checkins/${id}`),
    listClasses(),
    request<ServerReport>(`/teacher/checkins/${id}/report`),
  ])
  return {
    checkin: await toCheckin(found),
    classroom: classes.find((room) => room.id === found.class_id)!,
    received: found.received,
    report: report && { results: report.results, risk: report.risk, profiles: report.profiles, previousTitle: report.previous_title },
    unavailable: unavailable ?? undefined,
    waiting,
    rejected: rejected.map((reason) => ({ submission_id: '', checkin_id: id, reason })),
    sources: found.received ? ['live'] : [],
    consumerPaused: !consumer_running,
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
    return Promise.all(plans.map(async ({ question_id, progress, ...rest }) => {
      const question = question_id === null ? null : (await codesOf([question_id]))[0]
      const plan: ActionPlan = { ...rest, question }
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

export const setPlanNote = (id: number, note: string) => send('PUT', `/teacher/plans/${id}/note`, { note })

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
  note: string
}

export async function listHelp() {
  const found = await request<ServerHelp[]>('/teacher/help')
  const count = (status: HelpRequest['status']) => found.filter((h) => h.status === status).length
  const requests = found.map((h) => ({
    request: { id: h.id, class_id: h.class_id, name: h.name, topic: h.topic, message: h.message ?? '', date: h.requested_on, status: h.status, note: h.note },
    classroom: h.class_name,
  })) as { request: HelpRequest; classroom: string }[] | null
  return { counts: { new: count('new'), talked: count('talked'), done: count('done') }, requests }
}

export const setHelpStatus = (id: HelpRequest['id'], status: HelpRequest['status']) => send('PATCH', `/teacher/help/${id}`, { status })

export const setHelpNote = (id: HelpRequest['id'], note: string) => send('PUT', `/teacher/help/${id}/note`, { note })

export const deleteHelp = (id: HelpRequest['id']) => send('DELETE', `/teacher/help/${id}`)

interface ServerSurvey {
  title: string
  open: boolean
  questions: { id: number; topic: string; text: string; options: { code: number; label: string }[]; world: Record<string, number> | null }[]
}

export async function getSurvey(token: string) {
  const survey = await request<ServerSurvey>(`/public/survey/${encodeURIComponent(token)}`)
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
  request<{ open: boolean; questions: { id: number; ask: string; suggestions: string[] }[] }>(`/public/follow-up/${encodeURIComponent(token)}`)

export const answerFollowUp = (token: string, id: string, answers: Record<number, string>) =>
  send('POST', `/public/follow-up/${encodeURIComponent(token)}/answers`, { id, answers })

export const whatIf = (id: number, targets: Partial<Record<FocusKey, number>>) =>
  send<{ now: number; then: number }>('POST', `/teacher/checkins/${id}/what-if`, { targets })

interface ServerFollowUp {
  follow_up: FollowUp
  answered: number
  results: string[] | null
}

export async function listFollowUps(checkinId: number) {
  const found = await request<ServerFollowUp[]>(`/teacher/checkins/${checkinId}/follow-ups`)
  return found.map(({ follow_up, answered, results }) => ({ followUp: follow_up, answered, results, madeUp: false }))
}

export const askFollowUp = (checkinId: number, question: Wording & { focus: FocusKey | null }) =>
  send('POST', `/teacher/checkins/${checkinId}/follow-ups`, question)

export const updateFollowUp = (id: number, wording: Wording) => send('PUT', `/teacher/follow-ups/${id}`, wording)

export const closeFollowUp = (id: number) => send('POST', `/teacher/follow-ups/${id}/close`)

export const deleteFollowUp = (id: number) => send('DELETE', `/teacher/follow-ups/${id}`)

export const addMadeUpFollowUpAnswers: typeof fake.addMadeUpFollowUpAnswers = () => Promise.reject(new Error('Only in the demo'))
