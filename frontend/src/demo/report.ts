import type { Answers, Checkin, FocusKey, Report, Submission, Verdict } from '../api/types'
import { FOCUS, META, pisa, PROFILES } from './pisa'

export const MIN_ANSWERS = 5
const MIN_MODEL_QUESTIONS = 10

export function margin(hits: number, n: number): [number, number] {
  const z = 1.96
  const p = hits / n
  const mid = (p + (z * z) / (2 * n)) / (1 + (z * z) / n)
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / (1 + (z * z) / n)
  return [100 * Math.max(0, mid - half), 100 * Math.min(1, mid + half)]
}

export function verdict(bad: 'high' | 'low' | null, low: number, high: number, world: number): Verdict {
  if (world >= low && world <= high) return 'same'
  if (!bad) return 'different'
  return (low > world) === (bad === 'high') ? 'worse' : 'better'
}

const measured = (codes: number[], all: number[], shares: number[]) =>
  all.reduce((sum, c, i) => sum + (codes.includes(c) ? shares[i] : 0), 0)

export function share(code: string, subs: Submission[]) {
  const given = subs.filter((s) => s.answers[code] !== undefined)
  const hits = given.filter((s) => META[code].codes.includes(s.answers[code])).length
  return { n: given.length, hits, pct: given.length ? (100 * hits) / given.length : 0 }
}

function effect(code: string, answers: Answers) {
  const w = pisa.model.weights[code]
  const given = answers[code]
  return given === undefined ? w.blank : w.options[pisa.questions.find((q) => q.code === code)!.codes.indexOf(given)]
}

const probability = (total: number) => 1 / (1 + Math.exp(-(pisa.model.slope * total + pisa.model.intercept)))

function goodEffect(code: string) {
  const q = pisa.questions.find((x) => x.code === code)!
  const { codes, bad } = META[code]
  const good = q.codes.map((c, i) => [codes.includes(c) === (bad === 'low'), q.world[i], pisa.model.weights[code].options[i]] as const).filter(([ok]) => ok)
  return good.reduce((sum, [, w, e]) => sum + w * e, 0) / good.reduce((sum, [, w]) => sum + w, 0)
}

export function estimateIf(asked: string[], subs: Submission[], targets: Partial<Record<FocusKey, number>>) {
  const changed: Record<string, number> = {}
  for (const [key, target] of Object.entries(targets) as [FocusKey, number][]) {
    const { main, questions } = FOCUS[key]
    const now = share(main, subs).pct
    const part = META[main].bad === 'high' ? (now ? 1 - target / now : 0) : now < 100 ? (target - now) / (100 - now) : 0
    for (const q of questions) changed[q] = Math.min(1, Math.max(0, part))
  }
  const total = (s: Submission) =>
    asked.reduce((sum, q) => {
      const given = s.answers[q]
      const own = effect(q, s.answers)
      const isProblem = given !== undefined && META[q].codes.includes(given) === (META[q].bad === 'high')
      return sum + (isProblem && changed[q] ? own + changed[q] * (goodEffect(q) - own) : own)
    }, 0)
  return (100 * subs.reduce((sum, s) => sum + probability(total(s)), 0)) / subs.length
}

export const modelQuestions = (checkin: Checkin) => pisa.template.filter((q) => checkin.questions.includes(q))

function estimateRisk(asked: string[], subs: Submission[]): Report['risk'] {
  if (asked.length < MIN_MODEL_QUESTIONS) return null
  const average = (q: string) => subs.reduce((sum, s) => sum + effect(q, s.answers), 0) / subs.length
  return {
    share: estimateIf(asked, subs, {}),
    drivers: [...new Set(asked
      .map((q) => [q, average(q)] as const)
      .filter(([, e]) => e > 0.03)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .map(([q]) => META[q].topic))],
  }
}

function findProfiles(asked: string[], subs: Submission[]): Report['profiles'] {
  if (asked.length < MIN_MODEL_QUESTIONS) return null
  const { mean, sd, centers, world } = pisa.profiles
  const counts = centers.map(() => 0)
  for (const s of subs) {
    const z = pisa.template.map((q, i) => (s.answers[q] === undefined ? 0 : (s.answers[q] - mean[i]) / sd[i]))
    const distance = centers.map((c) => c.reduce((sum, v, i) => sum + (v - z[i]) ** 2, 0))
    counts[distance.indexOf(Math.min(...distance))]++
  }
  return PROFILES.map(([name, text], i) => ({ name, text, share: (100 * counts[i]) / subs.length, world: world[i] }))
}

export function buildReport(checkin: Checkin, subs: Submission[], previous: { title: string; subs: Submission[] } | null): Report | null {
  if (subs.length < MIN_ANSWERS) return null
  const results = checkin.questions.map((code) => {
    const meta = META[code]
    const q = pisa.questions.find((x) => x.code === code)!
    const { n, hits, pct } = share(code, subs)
    const [low, high] = n ? margin(hits, n) : [0, 100]
    const world = measured(meta.codes, q.codes, q.world)
    const before = previous && share(code, previous.subs)
    return {
      code, topic: meta.topic, measure: meta.measure, answered: n, share: pct, low, high, world,
      kosovo: measured(meta.codes, q.codes, q.kosovo),
      previous: before && before.n >= MIN_ANSWERS ? before.pct : null,
      verdict: n < MIN_ANSWERS ? ('few' as const) : verdict(meta.bad, low, high, world),
      options: q.options.map((label, i) => ({ label, count: subs.filter((s) => s.answers[code] === q.codes[i]).length, world: q.world[i] })),
    }
  })
  const asked = modelQuestions(checkin)
  return { results, risk: estimateRisk(asked, subs), profiles: findProfiles(asked, subs), previousTitle: previous?.title ?? null }
}

export function replayMatches(checkin: Checkin, subs: Submission[]) {
  return checkin.questions.every((code) => {
    const column = pisa.questions.findIndex((q) => q.code === code)
    return pisa.questions[column].codes.every(
      (c) => subs.filter((s) => s.answers[code] === c).length === pisa.replay.filter((r) => r[column] === c).length,
    )
  })
}
