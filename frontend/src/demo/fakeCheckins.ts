import { HELP_TOPICS, META, pisa } from './pisa'
import { buildReport, estimateIf, margin, MIN_ANSWERS, modelQuestions, replayMatches, share } from './report'
import { newToken, read, session, write } from './store'
import { ApiError } from '../api/client'
import type { ActionPlan, Answers, Checkin, CheckinDetail, ClassRoom, FocusKey, HelpRequest, Question, Submission, Wording } from '../api/types'

type Db = ReturnType<typeof read>

export function requireRole(role: string) {
  const me = session.get()
  if (!me) throw new ApiError(401, 'Please log in again')
  if (me.role !== role) throw new ApiError(403, 'You do not have access to this')
  return me
}

const currentTeacher = () => session.viewing() ?? requireRole('teacher')

function teacherWrite<T>(change: (db: Db) => T): T {
  if (session.viewing()) throw new ApiError(403, 'You can look at this account, but not change it')
  requireRole('teacher')
  return write(change)
}

function ownClass(db: Db, id: number) {
  const me = currentTeacher()
  const found = db.classes.find((c) => c.id === id && c.teacher_id === me.id)
  if (!found) throw new ApiError(404, 'Class not found')
  return found
}
function ownCheckin(db: Db, id: number) {
  const me = currentTeacher()
  const found = db.checkins.find((c) => c.id === id)
  if (!found || !db.classes.some((c) => c.id === found.class_id && c.teacher_id === me.id)) throw new ApiError(404, 'Check-in not found')
  return found
}

export const questionBank = (db: Db): Question[] =>
  pisa.questions.map((q) => ({
    code: q.code,
    topic: META[q.code].topic,
    text: db.questions[q.code]?.text ?? META[q.code].text,
    active: db.questions[q.code]?.active ?? true,
    options: q.options.map((label, i) => ({ code: q.codes[i], label })),
  }))

export async function listQuestions() {
  return questionBank(read())
}

export const templateQuestions = pisa.template

export async function listClasses() {
  const me = currentTeacher()
  const db = read()
  return db.classes.filter((c) => c.teacher_id === me.id).map((c) => ({ ...c, checkins: db.checkins.filter((k) => k.class_id === c.id).length }))
}

export async function saveClass(input: Pick<ClassRoom, 'name' | 'size'>, id?: number) {
  const me = requireRole('teacher')
  const name = input.name.trim()
  if (!name) throw new ApiError(422, 'Give the class a name')
  if (!Number.isInteger(input.size) || input.size < 5 || input.size > 60) throw new ApiError(422, 'Class size must be between 5 and 60. Results need at least 5 answers.')
  teacherWrite((db) => {
    if (db.classes.some((c) => c.teacher_id === me.id && c.name === name && c.id !== id)) throw new ApiError(409, `You already have a class called ${name}`)
    if (id === undefined) db.classes.push({ id: db.nextId++, teacher_id: me.id, name, size: input.size })
    else Object.assign(ownClass(db, id), { name, size: input.size })
  })
}

export async function deleteClass(id: number) {
  teacherWrite((db) => {
    ownClass(db, id)
    if (db.checkins.some((c) => c.class_id === id)) throw new ApiError(409, 'Delete the check-ins of this class first')
    if (db.help.some((h) => h.class_id === id)) throw new ApiError(409, 'This class still has help requests. Delete them first.')
    db.classes = db.classes.filter((c) => c.id !== id)
  })
}

export async function listCheckins() {
  const me = currentTeacher()
  const db = read()
  return db.checkins
    .flatMap((checkin) => {
      const classroom = db.classes.find((c) => c.id === checkin.class_id && c.teacher_id === me.id)
      return classroom ? [{ checkin, classroom, received: db.submissions.filter((s) => s.checkin_id === checkin.id).length }] : []
    })
    .sort((a, b) => b.checkin.id - a.checkin.id)
}

export async function saveCheckin(input: Pick<Checkin, 'title' | 'class_id' | 'questions'>, id?: number): Promise<number> {
  const title = input.title.trim()
  if (!title) throw new ApiError(422, 'Give the check-in a title')
  if (input.questions.length < 10 || input.questions.length > 12) throw new ApiError(422, 'Choose 10 to 12 questions')
  return teacherWrite((db) => {
    ownClass(db, input.class_id)
    const bank = questionBank(db)
    if (input.questions.some((q) => !bank.find((b) => b.code === q)?.active)) throw new ApiError(422, 'One of the questions is no longer available')
    const questions = bank.filter((q) => input.questions.includes(q.code)).map((q) => q.code)
    if (id === undefined) {
      const created: Checkin = { id: db.nextId++, class_id: input.class_id, title, questions, status: 'draft', token: newToken(), created_at: new Date().toISOString().slice(0, 10) }
      db.checkins.push(created)
      return created.id
    }
    const existing = ownCheckin(db, id)
    if (existing.status !== 'draft') throw new ApiError(409, 'Questions cannot change after a check-in opens')
    Object.assign(existing, { title, class_id: input.class_id, questions })
    return id
  })
}

export async function setCheckinStatus(id: number, status: 'open' | 'closed') {
  teacherWrite((db) => {
    const checkin = ownCheckin(db, id)
    if (checkin.status !== (status === 'open' ? 'draft' : 'open')) throw new ApiError(409, `This check-in is already ${checkin.status}`)
    checkin.status = status
  })
}

export async function deleteCheckin(id: number) {
  teacherWrite((db) => {
    ownCheckin(db, id)
    db.checkins = db.checkins.filter((c) => c.id !== id)
    db.submissions = db.submissions.filter((s) => s.checkin_id !== id)
    db.queue = db.queue.filter((s) => s.checkin_id !== id)
    db.rejected = db.rejected.filter((r) => r.checkin_id !== id)
    db.plans = db.plans.filter((p) => p.checkin_id !== id)
    const gone = db.followUps.filter((f) => f.checkin_id === id).map((f) => f.id)
    db.followUps = db.followUps.filter((f) => f.checkin_id !== id)
    db.followUpAnswers = db.followUpAnswers.filter((a) => !gone.includes(a.followup_id))
  })
}

export async function getCheckin(id: number): Promise<CheckinDetail> {
  const db = read()
  const checkin = ownCheckin(db, id)
  const subsOf = (c: number) => db.submissions.filter((s) => s.checkin_id === c)
  const subs = subsOf(id)
  const earlier = db.checkins.filter((c) => c.class_id === checkin.class_id && c.id < id && c.status !== 'draft').at(-1)
  const replayed = subs.filter((s) => s.source === 'replay')
  return {
    checkin,
    classroom: ownClass(db, checkin.class_id),
    received: subs.length,
    waiting: db.queue.filter((s) => s.checkin_id === id).length,
    rejected: db.rejected.filter((r) => r.checkin_id === id),
    sources: [...new Set(subs.map((s) => s.source))],
    consumerPaused: db.consumerPaused,
    replay: { sent: replayed.length, total: pisa.replay.length, matches: replayed.length === pisa.replay.length ? replayMatches(checkin, replayed) : null },
    report: buildReport(checkin, subs, earlier ? { title: earlier.title, subs: subsOf(earlier.id) } : null),
  }
}

function problem(db: Db, s: Submission) {
  const checkin = db.checkins.find((c) => c.id === s.checkin_id)
  if (!checkin) return 'The check-in no longer exists'
  if (db.submissions.some((x) => x.id === s.id)) return 'Repeated submission'
  for (const [code, option] of Object.entries(s.answers)) {
    if (!checkin.questions.includes(code)) return `Question ${code} is not in this check-in`
    if (!pisa.questions.find((q) => q.code === code)!.codes.includes(option)) return `Answer ${option} does not exist for ${code}`
  }
  const size = db.classes.find((c) => c.id === checkin.class_id)!.size
  if (db.submissions.filter((x) => x.checkin_id === checkin.id).length >= size) return `The class already has ${size} answers`
  return null
}

function consume(db: Db) {
  if (db.consumerPaused) return
  for (const s of db.queue) {
    const reason = problem(db, s)
    if (reason) db.rejected.push({ submission_id: s.id, checkin_id: s.checkin_id, reason })
    else db.submissions.push(s)
  }
  db.queue = []
}

function send(s: Submission) {
  write((db) => {
    db.queue.push(s)
    consume(db)
  })
}

export async function getSurvey(token: string) {
  const db = read()
  const checkin = db.checkins.find((c) => c.token === token && c.status !== 'draft')
  if (!checkin) throw new ApiError(404, 'This link does not work. Ask your teacher for a new one.')
  const bank = questionBank(db)
  const world = Object.fromEntries(pisa.questions.map((q) => [q.code, Object.fromEntries(q.codes.map((c, i) => [c, q.world[i]]))]))
  return { title: checkin.title, open: checkin.status === 'open', questions: checkin.questions.map((code) => bank.find((q) => q.code === code)!), world }
}

export async function submitAnswers(token: string, id: string, answers: Answers) {
  const checkin = read().checkins.find((c) => c.token === token && c.status !== 'draft')
  if (!checkin) throw new ApiError(404, 'This link does not work. Ask your teacher for a new one.')
  if (checkin.status === 'closed') throw new ApiError(409, 'This check-in is closed')
  if (!Object.keys(answers).length) throw new ApiError(422, 'Answer at least one question')
  send({ id, checkin_id: checkin.id, source: 'live', answers })
}

let timer: ReturnType<typeof setInterval> | undefined
let replaying: number | null = null
export const isReplaying = (id: number) => replaying === id

export function stopReplay() {
  clearInterval(timer)
  replaying = null
}

export function startReplay(id: number) {
  requireRole('teacher')
  stopReplay()
  replaying = id
  timer = setInterval(() => {
    const db = read()
    const checkin = db.checkins.find((c) => c.id === id)
    const used = new Set([...db.submissions, ...db.queue].map((s) => s.id).concat(db.rejected.map((r) => r.submission_id)))
    const next = pisa.replay.findIndex((_, i) => !used.has(`replay-${id}-${i}`))
    if (checkin?.status !== 'open' || next < 0) return stopReplay()
    const answers: Answers = {}
    pisa.questions.forEach((q, column) => {
      const given = pisa.replay[next][column]
      if (given !== null && checkin.questions.includes(q.code)) answers[q.code] = given
    })
    send({ id: `replay-${id}-${next}`, checkin_id: id, source: 'replay', answers })
  }, 450)
}

export async function sendBad(id: number, kind: 'repeat' | 'invalid') {
  requireRole('teacher')
  const db = read()
  const checkin = ownCheckin(db, id)
  const last = db.submissions.filter((s) => s.checkin_id === id).at(-1)
  if (kind === 'repeat') {
    if (!last) throw new ApiError(409, 'There is no answer to repeat yet')
    send(last)
  } else send({ id: `invalid-${newToken()}`, checkin_id: id, source: 'live', answers: { [checkin.questions[0]]: 99 } })
}

export async function pauseConsumer(paused: boolean) {
  requireRole('teacher')
  teacherWrite((db) => {
    db.consumerPaused = paused
    consume(db)
  })
}

export async function listPlans(checkinId?: number) {
  const db = read()
  const mine = (await listCheckins()).filter((c) => checkinId === undefined || c.checkin.id === checkinId)
  return db.plans.flatMap((plan) => {
    const owner = mine.find((c) => c.checkin.id === plan.checkin_id)
    return owner ? [{ plan, title: owner.checkin.title, classroom: owner.classroom.name, about: plan.question && META[plan.question].measure, progress: progress(db, plan) }] : []
  })
}

function progress(db: Db, plan: ActionPlan) {
  if (plan.goal === null || !plan.question) return null
  const result = (c: Checkin) => share(plan.question!, db.submissions.filter((s) => s.checkin_id === c.id))
  const from = db.checkins.find((c) => c.id === plan.checkin_id)!
  const start = result(from)
  const later = db.checkins.filter((c) => c.class_id === from.class_id && c.id > from.id && result(c).n >= MIN_ANSWERS).at(-1)
  if (start.n < MIN_ANSWERS) return null
  if (!later) return { start: start.pct, latest: null }
  const { pct, hits, n } = result(later)
  const [low, high] = margin(hits, n)
  return {
    start: start.pct,
    latest: { title: later.title, pct, reached: META[plan.question].bad === 'high' ? pct <= plan.goal : pct >= plan.goal, unsure: start.pct >= low && start.pct <= high },
  }
}

type PlanInput = Pick<ActionPlan, 'text' | 'due_date' | 'question' | 'goal'>

export async function savePlan(checkinId: number, input: PlanInput, id?: number) {
  const text = input.text.trim()
  if (!text) throw new ApiError(422, 'Write what you will do')
  if (!input.due_date) throw new ApiError(422, 'Choose a date')
  if (input.goal !== null) {
    if (!input.question || !META[input.question].bad) throw new ApiError(422, 'A goal needs a question where higher or lower is clearly better')
    if (!Number.isInteger(input.goal) || input.goal < 0 || input.goal > 100) throw new ApiError(422, 'The goal must be a whole number from 0 to 100')
  }
  teacherWrite((db) => {
    const checkin = ownCheckin(db, checkinId)
    if (input.question && !checkin.questions.includes(input.question)) throw new ApiError(422, 'That question is not in this check-in')
    if (id === undefined) db.plans.push({ ...input, text, id: db.nextId++, checkin_id: checkinId, status: 'open', note: '' })
    else Object.assign(ownPlan(db, id), { ...input, text })
  })
}

function ownPlan(db: Db, id: number) {
  const plan = db.plans.find((p) => p.id === id)
  if (!plan) throw new ApiError(404, 'Action plan not found')
  ownCheckin(db, plan.checkin_id)
  return plan
}

export async function setPlanStatus(id: number, status: ActionPlan['status']) {
  teacherWrite((db) => void (ownPlan(db, id).status = status))
}

export async function setPlanNote(id: number, note: string) {
  teacherWrite((db) => void (ownPlan(db, id).note = note.trim().slice(0, 2000)))
}

export async function deletePlan(id: number) {
  teacherWrite((db) => {
    ownPlan(db, id)
    db.plans = db.plans.filter((p) => p.id !== id)
  })
}

export async function whatIf(id: number, targets: Partial<Record<FocusKey, number>>) {
  const db = read()
  const checkin = ownCheckin(db, id)
  const subs = db.submissions.filter((s) => s.checkin_id === id)
  if (subs.length < MIN_ANSWERS) throw new ApiError(409, 'Results stay hidden until 5 students have answered')
  const asked = modelQuestions(checkin)
  return { now: estimateIf(asked, subs, {}), then: estimateIf(asked, subs, targets) }
}

export async function listFollowUps(checkinId: number) {
  const db = read()
  const { token } = ownCheckin(db, checkinId)
  return db.followUps.filter((f) => f.checkin_id === checkinId).map((followUp) => {
    const given = db.followUpAnswers.filter((a) => a.followup_id === followUp.id)
    return {
      followUp: { ...followUp, token }, answered: given.length, madeUp: given.some((a) => a.source === 'sample'),
      results: given.length < MIN_ANSWERS ? null : [...given].sort((a, b) => a.id.localeCompare(b.id)).map((a) => a.text),
    }
  })
}

function clean({ ask, suggestions }: Wording): Wording {
  if (!ask.trim()) throw new ApiError(422, 'Write the question first')
  return { ask: ask.trim().slice(0, 300), suggestions: [...new Set(suggestions.map((s) => s.trim().slice(0, 100)).filter(Boolean))].slice(0, 8) }
}

export async function askFollowUp(checkinId: number, question: Wording & { focus: FocusKey | null }) {
  const wording = clean(question)
  teacherWrite((db) => {
    if (ownCheckin(db, checkinId).status === 'draft') throw new ApiError(409, 'Open the check-in first')
    const asked = db.followUps.filter((f) => f.checkin_id === checkinId)
    if (question.focus && asked.some((f) => f.focus === question.focus)) throw new ApiError(409, 'You already asked about this')
    if (asked.length >= 10) throw new ApiError(409, 'You can ask at most 10 questions')
    db.followUps.push({ id: db.nextId++, checkin_id: checkinId, focus: question.focus, ...wording, token: newToken(), status: 'open' })
  })
}

export async function updateFollowUp(id: number, input: Wording) {
  const wording = clean(input)
  teacherWrite((db) => {
    const found = ownFollowUp(db, id)
    if (wording.ask !== found.ask && db.followUpAnswers.some((a) => a.followup_id === id)) {
      throw new ApiError(409, 'Students have already answered this wording. Delete it and ask a new question.')
    }
    Object.assign(found, wording)
  })
}

function ownFollowUp(db: Db, id: number) {
  const found = db.followUps.find((f) => f.id === id)
  if (!found) throw new ApiError(404, 'Question not found')
  ownCheckin(db, found.checkin_id)
  return found
}

export async function closeFollowUp(id: number) {
  teacherWrite((db) => void (ownFollowUp(db, id).status = 'closed'))
}

export async function deleteFollowUp(id: number) {
  teacherWrite((db) => {
    ownFollowUp(db, id)
    db.followUps = db.followUps.filter((f) => f.id !== id)
    db.followUpAnswers = db.followUpAnswers.filter((a) => a.followup_id !== id)
  })
}

function followUpsOf(db: Db, token: string) {
  const checkin = db.checkins.find((c) => c.token === token && c.status !== 'draft')
  if (!checkin) throw new ApiError(404, 'This link does not work. Ask your teacher for a new one.')
  return { checkin, asked: db.followUps.filter((f) => f.checkin_id === checkin.id) }
}

export async function getFollowUp(token: string) {
  const questions = followUpsOf(read(), token).asked.filter((f) => f.status === 'open')
    .map((f) => ({ id: f.id, ask: f.ask, suggestions: f.suggestions }))
  return { open: questions.length > 0, questions }
}

function addFollowUpAnswers(db: Db, token: string, id: string, answers: Record<number, string>, source: 'live' | 'sample') {
  const { checkin, asked } = followUpsOf(db, token)
  const written = Object.entries(answers).map(([key, text]) => [Number(key), text.trim().slice(0, 500)] as const).filter(([, text]) => text)
  if (!written.length) throw new ApiError(422, 'Write an answer first')
  const size = db.classes.find((c) => c.id === checkin.class_id)!.size
  for (const [followUp, text] of written) {
    const found = asked.find((f) => f.id === followUp)
    if (!found) throw new ApiError(422, 'That question was not asked')
    if (found.status === 'closed') throw new ApiError(409, 'This question is closed')
    const answerId = `${id}:${followUp}`
    if (db.followUpAnswers.some((a) => a.id === answerId)) continue
    if (db.followUpAnswers.filter((a) => a.followup_id === followUp).length >= size) throw new ApiError(409, 'Everyone in this class has already answered')
    db.followUpAnswers.push({ id: answerId, followup_id: followUp, text, source })
  }
}

export async function answerFollowUp(token: string, id: string, answers: Record<number, string>) {
  write((db) => addFollowUpAnswers(db, token, id, answers, 'live'))
}

export async function addMadeUpFollowUpAnswers(id: number) {
  teacherWrite((db) => {
    const { checkin_id, suggestions } = ownFollowUp(db, id)
    const { token } = db.checkins.find((c) => c.id === checkin_id)!
    const texts = suggestions.length ? suggestions : ['More time to ask questions', 'More group work']
    for (const n of [0, 0, 0, 0, 0, 1, 1, 1, 2, 3, 4, 5]) addFollowUpAnswers(db, token, newToken(), { [id]: texts[n % texts.length] }, 'sample')
  })
}

export async function requestHelp(token: string, input: Pick<HelpRequest, 'name' | 'topic' | 'message'>) {
  const name = input.name.trim()
  if (!name) throw new ApiError(422, 'Write your name, so your teacher knows who to talk to')
  if (!HELP_TOPICS.includes(input.topic)) throw new ApiError(422, 'Choose what it is about')
  write((db) => {
    const checkin = db.checkins.find((c) => c.token === token && c.status !== 'draft')
    if (!checkin) throw new ApiError(404, 'This link does not work. Ask your teacher for a new one.')
    db.help.push({ id: db.nextId++, class_id: checkin.class_id, name, topic: input.topic, message: input.message.trim().slice(0, 500), date: new Date().toISOString().slice(0, 10), status: 'new', note: '' })
  })
}

export async function listHelp() {
  const me = currentTeacher()
  const db = read()
  const order = { new: 0, talked: 1, done: 2 }
  const all = db.help.flatMap((request) => {
    const room = db.classes.find((c) => c.id === request.class_id && c.teacher_id === me.id)
    return room ? [{ request, classroom: room.name }] : []
  })
  const count = (status: HelpRequest['status']) => all.filter((h) => h.request.status === status).length
  return {
    counts: { new: count('new'), talked: count('talked'), done: count('done') },
    requests: session.viewing() ? null : all.sort((a, b) => order[a.request.status] - order[b.request.status] || a.request.name.localeCompare(b.request.name)),
  }
}

function ownHelp(db: Db, id: HelpRequest['id']) {
  const found = db.help.find((h) => h.id === id)
  if (!found) throw new ApiError(404, 'Request not found')
  ownClass(db, found.class_id)
  return found
}

export async function setHelpStatus(id: HelpRequest['id'], status: HelpRequest['status']) {
  teacherWrite((db) => void (ownHelp(db, id).status = status))
}

export async function setHelpNote(id: HelpRequest['id'], note: string) {
  teacherWrite((db) => void (ownHelp(db, id).note = note.trim().slice(0, 2000)))
}

export async function deleteHelp(id: HelpRequest['id']) {
  teacherWrite((db) => {
    ownHelp(db, id)
    db.help = db.help.filter((h) => h.id !== id)
  })
}
