import { useState } from 'react'
import { addMadeUpFollowUpAnswers, askFollowUp, closeFollowUp, deleteFollowUp, listFollowUps, updateFollowUp } from '../api/checkins'
import type { FocusKey, Report, Wording } from '../api/types'
import { DEMO } from '../api/mode'
import { useApi } from '../api/useApi'
import { useShareOrigin } from '../api/useShareOrigin'
import { FOCUS } from '../demo/pisa'
import { plural } from '../format'
import QrCode from './QrCode'
import { ConfirmButton, EditButton, Modal, Source, Tag } from './ui'
import { useReadOnly } from '../auth/ViewContext'
import { TRASH } from './icons'

type Question = Wording & { key: string; focus: FocusKey | null }

function Editor({ value, onChange, locked = false }: { value: Wording; onChange: (v: Wording) => void; locked?: boolean }) {
  const { ask, suggestions } = value
  const set = (next: string[]) => onChange({ ask, suggestions: next })
  return (
    <div className="editor">
      <textarea aria-label="Question" rows={1} value={ask} maxLength={300} readOnly={locked} onChange={(e) => onChange({ ask: e.target.value, suggestions })} placeholder="Write your question" />
      {locked && <p className="muted small">Already answered, so the wording is fixed.</p>}
      <p className="muted small">Suggested answers</p>
      <ul>
        {suggestions.map((text, i) => (
          <li key={i}>
            <input aria-label={`Suggestion ${i + 1}`} value={text} maxLength={100} onChange={(e) => set(suggestions.map((s, n) => (n === i ? e.target.value : s)))} />
            <button type="button" className="icon delete" aria-label={`Delete suggestion ${i + 1}`} title="Delete" onClick={() => set(suggestions.filter((_, n) => n !== i))}>{TRASH}</button>
          </li>
        ))}
      </ul>
      {suggestions.length < 8 && <button type="button" className="quiet" onClick={() => set([...suggestions, ''])}>+ Add suggestion</button>}
    </div>
  )
}

export default function FollowUps({ id, report }: { id: number; report: Report }) {
  const { data, reload } = useApi(() => listFollowUps(id), `followups:${id}`, DEMO ? 1000 : 3000)
  const readOnly = useReadOnly()
  const origin = useShareOrigin()
  const [failed, setFailed] = useState('')
  // What the teacher has changed before sending: reworded or removed suggestions, and their own questions.
  const [edited, setEdited] = useState<Record<string, Question>>({})
  const [removed, setRemoved] = useState<string[]>([])
  const [own, setOwn] = useState<Question[]>([])
  const [editing, setEditing] = useState<{ id: number; wording: Wording; locked: boolean } | null>(null)
  const [refused, setRefused] = useState('')
  const [adding, setAdding] = useState<Wording | null>(null)
  const run = (action: Promise<void>) => void action.then(() => { setFailed(''); reload() }, (e: Error) => { setFailed(e.message); reload() })

  const topics = (Object.keys(FOCUS) as FocusKey[]).filter((f) => report.results.some((r) => r.code === FOCUS[f].main) && !data?.some((d) => d.followUp.focus === f))
  const drafts: Question[] = [
    ...topics.filter((f) => !removed.includes(f)).map((f) => edited[f] ?? { key: f, focus: f, ask: FOCUS[f].ask, suggestions: FOCUS[f].suggestions }),
    ...own,
  ]
  const change = (q: Question, wording: Wording) => {
    const next = { ...q, ...wording }
    if (q.focus) setEdited((all) => ({ ...all, [q.key]: next }))
    else setOwn((all) => all.map((o) => (o.key === q.key ? next : o)))
  }
  const drop = (q: Question) => {
    if (q.focus) setRemoved((all) => [...all, q.key])
    else setOwn((all) => all.filter((o) => o.key !== q.key))
  }
  const send = async () => {
    for (const q of drafts) {
      await askFollowUp(id, { focus: q.focus, ask: q.ask, suggestions: q.suggestions })
      if (!q.focus) setOwn((all) => all.filter((o) => o.key !== q.key))
    }
  }
  const save = () => updateFollowUp(editing!.id, editing!.wording).then(() => { setEditing(null); reload() }, (e: Error) => setRefused(e.message))

  const open = data?.filter((d) => d.followUp.status === 'open') ?? []
  const url = open.length ? `${origin}/f/${open[0].followUp.token}` : ''
  const close = async () => { for (const d of open) await closeFollowUp(d.followUp.id) }
  return (
    <section className="ask">
      <div>
        <h2>Ask the class what would help</h2>
        <p className="muted small">{readOnly ? 'Anonymous questions the teacher can send after a check-in.' : 'Anonymous. All questions share one page.'}</p>
      </div>
      {failed && <p role="alert" className="error">{failed}</p>}
      {!readOnly && url && (
        <div className="stack">
          <div className="row">
            <input className="link-box" aria-label="Follow-up link" readOnly value={url} onFocus={(e) => e.target.select()} />
            <a className="button" href={url} target="_blank" rel="noreferrer">Answer as a student</a>
            <button onClick={() => run(close())}>Stop collecting</button>
          </div>
          <QrCode url={url} title="QR code of the follow-up link" />
        </div>
      )}
      {data && data.length > 0 && (
        <div className="list">
          {data.map(({ followUp, answered, madeUp, results }) => (
            <div key={followUp.id} className="item">
              <details>
                <summary>{followUp.ask}</summary>
                <ul className="muted small">{followUp.suggestions.map((s) => <li key={s}>{s}</li>)}</ul>
              </details>
              <div className="actions small muted">
                <Tag kind={followUp.status} />
                <span>{plural(answered, 'answer')}{!results && ', shown after 5'}</span>
                {madeUp && <Source kind="sample" />}
                {!readOnly && <>
                  {DEMO && followUp.status === 'open' && !madeUp && <button className="quiet" onClick={() => run(addMadeUpFollowUpAnswers(followUp.id))}>Demo: add 12 made-up answers</button>}
                  <EditButton label="Edit question" onClick={() => { setRefused(''); setEditing({ id: followUp.id, wording: followUp, locked: answered > 0 }) }} />
                </>}
              </div>
              {results && <ul className="quotes">{results.map((text, i) => <li key={i}>{text}</li>)}</ul>}
              {!readOnly && <ConfirmButton className="trash" label="Delete question" question="Delete this question and its answers?" onConfirm={() => run(deleteFollowUp(followUp.id))}>{TRASH}</ConfirmButton>}
            </div>
          ))}
        </div>
      )}
      {readOnly ? !data?.length && <p className="muted">No question was sent.</p> : data && (
        <>
          {drafts.length > 0 && (
            <div className="list">
              {data.length > 0 && <p className="muted small item">Not sent yet</p>}
              {drafts.map((q) => (
                <div key={q.key} className="item">
                  <details className="draft">
                    <summary><span className="closed">{q.ask || 'New question'}</span><span className="opened muted small">Question</span></summary>
                    <Editor value={q} onChange={(wording) => change(q, wording)} />
                  </details>
                  {q.focus
                    ? <button type="button" className="trash" aria-label="Delete question" title="Delete question" onClick={() => drop(q)}>{TRASH}</button>
                    : <ConfirmButton className="trash" label="Delete question" question="Delete this question?" onConfirm={() => drop(q)}>{TRASH}</ConfirmButton>}
                </div>
              ))}
            </div>
          )}
          <div className="row">
            <button className="quiet" onClick={() => setAdding({ ask: '', suggestions: [''] })}>+ Write your own</button>
            {removed.length > 0 && <button className="quiet" onClick={() => setRemoved([])}>Restore deleted</button>}
            {drafts.length > 0 && <button className="primary send-all" onClick={() => run(send())}>Send {plural(drafts.length, 'question')}</button>}
          </div>
        </>
      )}
      {adding && (
        <Modal title="Write your own question" onClose={() => setAdding(null)}>
          <Editor value={adding} onChange={setAdding} />
          <div className="row">
            <button className="primary" disabled={!adding.ask.trim()} onClick={() => { setOwn([...own, { key: `own-${Date.now()}`, focus: null, ...adding }]); setAdding(null) }}>Add question</button>
            <button onClick={() => setAdding(null)}>Cancel</button>
          </div>
        </Modal>
      )}
      {editing && (
        <Modal title="Edit question" onClose={() => setEditing(null)}>
          <Editor value={editing.wording} locked={editing.locked} onChange={(wording) => setEditing({ ...editing, wording })} />
          {refused && <p role="alert" className="error">{refused}</p>}
          <div className="row">
            <button className="primary" onClick={() => void save()}>Save</button>
            <button onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </Modal>
      )}
    </section>
  )
}
