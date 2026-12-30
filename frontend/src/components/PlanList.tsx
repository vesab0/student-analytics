import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { deletePlan, listPlans, savePlan, setPlanNote, setPlanStatus } from '../api/checkins'
import type { ActionPlan } from '../api/types'
import { META } from '../demo/pisa'
import { date, pct } from '../format'
import Note from './Note'
import { ConfirmButton, EditButton, Modal } from './ui'
import { useReadOnly } from '../auth/ViewContext'
import { TRASH } from './icons'

type Row = Awaited<ReturnType<typeof listPlans>>[number]
export type PlanTopic = [code: string, measure: string]

const inTwoWeeks = () => new Date(Date.now() + 14 * 86_400_000).toISOString().slice(0, 10)

export function PlanForm({ checkinId, topics, plan, start, onDone, onCancel }: {
  checkinId: number; topics: PlanTopic[]; plan?: ActionPlan; start?: { question: string; goal: number }; onDone: () => void; onCancel: () => void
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
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  )
}

export function PlanList({ rows, topicsOf, onChange, showCheckin = false }: {
  rows: Row[]; topicsOf: (checkinId: number) => PlanTopic[]; onChange: () => void; showCheckin?: boolean
}) {
  const readOnly = useReadOnly()
  const [editing, setEditing] = useState<ActionPlan | null>(null)
  const [error, setError] = useState('')
  const run = (action: Promise<void>) => action.then(() => { setError(''); onChange() }, (e: Error) => setError(e.message))
  if (!rows.length) return <p className="muted">No action plans yet.</p>
  const todo = rows.filter(({ plan }) => plan.status === 'open')
  const done = rows.filter(({ plan }) => plan.status !== 'open')

  const list = (items: Row[]) => (
    <ul className="todo">
      {items.map(({ plan, title, classroom, about, progress }) => (
        <li key={plan.id}>
          <div>
            <p>
              {about
                ? <>You want to help <strong>{classroom}</strong> with: <strong>{about}</strong></>
                : <>You made a plan for <strong>{classroom}</strong></>}
            </p>
            <blockquote>{plan.text}</blockquote>
            {plan.goal !== null && (
              <p className="small">
                Goal: {plan.goal}%{progress && <>. It was {pct(progress.start)}. {progress.latest
                  ? <>Now it is {pct(progress.latest.pct)}, <strong>{progress.latest.reached ? 'goal reached' : 'not there yet'}</strong>{progress.latest.unsure && ' (the change could be chance)'}.</>
                  : 'Run another check-in to see if it changed.'}</>}
              </p>
            )}
            <p className="muted small">
              {plan.status === 'open' ? 'Do it by' : 'Was due'} {date(plan.due_date)}
              {showCheckin && <> · <Link to={`/checkins/${plan.checkin_id}`}>{title}</Link></>}
            </p>
          </div>
          {!readOnly && (
            <div className="actions small">
              {plan.status === 'open'
                ? <button className="primary" onClick={() => run(setPlanStatus(plan.id, 'done'))}>I did this</button>
                : <button onClick={() => run(setPlanStatus(plan.id, 'open'))}>Move back to to-do</button>}
              <EditButton label="Edit plan" onClick={() => setEditing(plan)} />
              <ConfirmButton className="icon delete" label="Delete plan" question="Delete this plan?" onConfirm={() => run(deletePlan(plan.id))}>{TRASH}</ConfirmButton>
            </div>
          )}
          <Note value={plan.note} readOnly={readOnly} onSave={(note) => setPlanNote(plan.id, note).then(onChange)} />
        </li>
      ))}
    </ul>
  )

  return (
    <>
      {error && <p role="alert" className="error">{error}</p>}
      {todo.length ? list(todo) : <p className="muted">Nothing left to do.</p>}
      {done.length > 0 && (
        <details>
          <summary>Done ({done.length})</summary>
          {list(done)}
        </details>
      )}
      {editing && (
        <Modal title="Edit action plan" onClose={() => setEditing(null)}>
          <PlanForm checkinId={editing.checkin_id} topics={topicsOf(editing.checkin_id)} plan={editing} onCancel={() => setEditing(null)} onDone={() => { setEditing(null); onChange() }} />
        </Modal>
      )}
    </>
  )
}
