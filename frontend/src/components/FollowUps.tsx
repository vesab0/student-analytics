import { useState } from 'react'
import { addMadeUpFollowUpAnswers, askFollowUp, closeFollowUp, deleteFollowUp, listFollowUps } from '../api/checkins'
import type { FocusKey, Report } from '../api/types'
import { DEMO } from '../api/mode'
import { useApi } from '../api/useApi'
import { FOCUS } from '../demo/pisa'
import { pct, plural } from '../format'
import { Card, ConfirmButton, Source, Tag } from './ui'
import { useReadOnly } from '../auth/ViewContext'

export default function FollowUps({ id, report }: { id: number; report: Report }) {
  const { data, reload } = useApi(() => listFollowUps(id), `followups:${id}`, DEMO ? 1000 : 3000)
  const readOnly = useReadOnly()
  const [failed, setFailed] = useState('')
  const run = (action: Promise<void>) => void action.then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  const left = (Object.keys(FOCUS) as FocusKey[]).filter((f) => report.results.some((r) => r.code === FOCUS[f].main) && !data?.some((d) => d.followUp.focus === f))
  return (
    <Card title="Ask the class what would help">
      <p className="muted">{readOnly ? 'One anonymous question the teacher can send after a check-in.' : 'The numbers show what happens, not why. Send one anonymous question before you decide what to do.'}</p>
      {failed && <p role="alert" className="error">{failed}</p>}
      {data?.map(({ followUp, answered, madeUp, results }) => {
        const url = `${location.origin}/f/${followUp.token}`
        return (
          <section key={followUp.id} className="stack" style={{ borderTop: '1px solid var(--grid)', paddingTop: 12 }}>
            <div className="row"><strong>{FOCUS[followUp.focus].title}</strong><Tag kind={followUp.status} />{madeUp && <Source kind="sample" />}</div>
            <p>{FOCUS[followUp.focus].ask}</p>
            {followUp.status === 'open' && !readOnly && (
              <div className="row">
                <input className="link-box" aria-label="Follow-up link" readOnly value={url} onFocus={(e) => e.target.select()} />
                <a className="button" href={url} target="_blank" rel="noreferrer">Answer as a student</a>
              </div>
            )}
            {!results ? <p className="muted">{plural(answered, 'answer')} so far. Shown after 5.</p> : (
              <div className="scroll"><table>
                <thead><tr><th>What would help most</th><th className="num">Students</th><th className="num">Share</th></tr></thead>
                <tbody>{results.map((r) => <tr key={r.label}><td>{r.label}</td><td className="num">{r.count}</td><td className="num">{pct((100 * r.count) / answered)}</td></tr>)}</tbody>
              </table></div>
            )}
            {!readOnly && <div className="row">
              {followUp.status === 'open' && <button onClick={() => run(closeFollowUp(followUp.id))}>Stop collecting</button>}
              {DEMO && followUp.status === 'open' && !madeUp && <button onClick={() => run(addMadeUpFollowUpAnswers(followUp.id))}>Demo: add 12 made-up answers</button>}
              <ConfirmButton question="Delete this question and its answers?" onConfirm={() => run(deleteFollowUp(followUp.id))}>Delete</ConfirmButton>
            </div>}
          </section>
        )
      })}
      {readOnly ? !data?.length && <p className="muted">No question was sent.</p> : left.length > 0 && <div className="row">{left.map((f) => <button key={f} onClick={() => run(askFollowUp(id, f))}>Ask about {FOCUS[f].title.toLowerCase()}</button>)}</div>}
    </Card>
  )
}
