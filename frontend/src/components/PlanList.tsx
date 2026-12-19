import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { deletePlan, listPlans, savePlan, setPlanStatus } from '../api/checkins'
import type { ActionPlan } from '../api/types'
import { META } from '../demo/pisa'
import { date, pct } from '../format'
import { ConfirmButton, Tag } from './ui'
import { useReadOnly } from '../auth/ViewContext'

type Row = Awaited<ReturnType<typeof listPlans>>[number]
export type PlanTopic = [code: string, measure: string]

const inTwoWeeks = () => new Date(Date.now() + 14 * 86_400_000).toISOString().slice(0, 10)

export function PlanForm({ checkinId, topics, plan, start, onDone, onCancel }: {
  checkinId: number; topics: PlanTopic[]; plan?: ActionPlan; start?: { question: string; goal: number }; onDone: () => void; onCancel?: () => void
}) {
  const [text, setText] = useState(plan?.text ?? '')
  const [due, setDue] = useState(plan?.due_date ?? inTwoWeeks)
  const [question, setQuestion] = useState(plan ? (plan.question ?? '') : (start?.question ?? ''))
  const [goal, setGoal] = useState(String(plan ? (plan.goal ?? '') : (start?.goal ?? '')))
  const canHaveGoal = Boolean(question && META[question].bad)
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await savePlan(checkinId, { text, due_date: due, question: question || null, goal: canHaveGoal && goal ? Number(goal) : null }, plan?.id)
      setText('')
      setGoal('')
      setError('')
      onDone()
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <form className="stack" onSubmit={submit}>
      <label>What will you do?<textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Agree with the class to keep phones in bags during lessons" /></label>
      <div className="filters">
        <label>About
          <select value={question} onChange={(e) => setQuestion(e.target.value)}>
            <option value="">The whole check-in</option>
            {topics.map(([code, measure]) => <option key={code} value={code}>{measure}</option>)}
          </select>
        </label>
        {canHaveGoal && <label>Goal in %, optional<input type="number" min={0} max={100} value={goal} onChange={(e) => setGoal(e.target.value)} style={{ width: 130 }} /></label>}
        <label>Do it by<input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button className="primary">{plan ? 'Save changes' : 'Add action plan'}</button>
        {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  )
}

export function PlanList({ rows, topicsOf, onChange, showCheckin = false }: {
  rows: Row[]; topicsOf: (checkinId: number) => PlanTopic[]; onChange: () => void; showCheckin?: boolean
}) {
  const readOnly = useReadOnly()
  const [editing, setEditing] = useState<number | null>(null)
  const [error, setError] = useState('')
  const run = (action: Promise<void>) => action.then(() => { setError(''); onChange() }, (e: Error) => setError(e.message))
  if (!rows.length) return <p className="muted">No action plans yet.</p>
  return (
    <>
      {error && <p role="alert" className="error">{error}</p>}
      <ul className="compare">
        {rows.map(({ plan, title, classroom, about, progress }) => (
          <li key={plan.id} style={{ display: 'block' }}>
            {editing === plan.id ? (
              <PlanForm checkinId={plan.checkin_id} topics={topicsOf(plan.checkin_id)} plan={plan} onCancel={() => setEditing(null)} onDone={() => { setEditing(null); onChange() }} />
            ) : (
              <div className="stack">
                <div>
                  <p>{plan.text}</p>
                  <p className="muted small">
                    {showCheckin && <><Link to={`/checkins/${plan.checkin_id}`}>{classroom}, {title}</Link>. </>}
                    {about ?? 'The whole check-in'}. Due {date(plan.due_date)}
                  </p>
                  {plan.goal !== null && (
                    <p className="small">
                      Goal: {plan.goal}%.{progress && <> Started at {pct(progress.start)}. {progress.latest
                        ? <><strong>{progress.latest.title}: {pct(progress.latest.pct)}, {progress.latest.reached ? 'goal reached' : 'not there yet'}.</strong>{progress.latest.unsure && ' The change is small enough to be chance.'}</>
                        : 'Run another check-in to see if it changed.'}</>}
                    </p>
                  )}
                </div>
                <div className="row">
                  <Tag kind={plan.status} />
                  {!readOnly && <><button onClick={() => run(setPlanStatus(plan.id, plan.status === 'open' ? 'done' : 'open'))}>{plan.status === 'open' ? 'Mark as done' : 'Reopen'}</button>
                  <button onClick={() => setEditing(plan.id)}>Edit</button>
                  <ConfirmButton question="Delete this plan?" onConfirm={() => run(deletePlan(plan.id))}>Delete</ConfirmButton></>}
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
