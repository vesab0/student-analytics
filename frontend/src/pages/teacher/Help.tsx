import { useState } from 'react'
import { deleteHelp, listHelp, setHelpNote, setHelpStatus } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import Note from '../../components/Note'
import { Card, ConfirmButton, PageHead, Stat, Status } from '../../components/ui'
import { date, plural } from '../../format'
import { TRASH } from '../../components/icons'

export default function Help() {
  const { data, error, reload } = useApi(listHelp, 'help', 2000)
  const [failed, setFailed] = useState('')
  const run = (action: Promise<void>) => void action.then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  const requests = data?.requests ?? []
  // On screen there are only two states: still waiting, or done. A request saved as "talked" counts as done.
  const waiting = requests.filter(({ request }) => request.status === 'new')
  const done = requests.filter(({ request }) => request.status !== 'new')

  const list = (rows: typeof requests) => (
    <ul className="todo">{rows.map(({ request: r, classroom }) => (
      <li key={r.id}>
        <div>
          <p><strong>{r.name}</strong> says they have trouble with: <strong>{r.topic}</strong></p>
          {r.message && <blockquote>{r.message}</blockquote>}
          <p className="muted small">{classroom} · {date(r.date)}</p>
        </div>
        <div className="actions small">
          {r.status === 'new'
            ? <button className="primary" onClick={() => run(setHelpStatus(r.id, 'done'))}>I talked to them</button>
            : <button onClick={() => run(setHelpStatus(r.id, 'new'))}>Move back to waiting</button>}
          <ConfirmButton className="icon delete" label="Delete request" question="Delete this request?" onConfirm={() => run(deleteHelp(r.id))}>{TRASH}</ConfirmButton>
        </div>
        <Note value={r.note} onSave={(note) => setHelpNote(r.id, note).then(reload)} />
      </li>
    ))}</ul>
  )

  return (
    <>
      <PageHead title="Help requests">Students who asked to talk with {data && !data.requests ? 'this teacher' : 'you'}. Their survey answers stay anonymous and can’t be opened from here.</PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      {!data ? <Status error={error} /> : !data.requests ? (
        <Card title={plural(data.counts.new + data.counts.talked + data.counts.done, 'request')}>
          <div className="stats" style={{ border: 0, padding: 0 }}>
            <Stat label="Waiting" value={data.counts.new} /><Stat label="Done" value={data.counts.talked + data.counts.done} />
          </div>
          <p className="muted">Names and messages are only for the teacher. That is what students were told when they wrote them.</p>
        </Card>
      ) : (
        <section className="plain">
          <h2>{waiting.length ? `${plural(waiting.length, 'student is', 'students are')} waiting` : 'Nobody is waiting'}</h2>
          {waiting.length ? list(waiting) : <p className="muted">Students can ask for a talk after they answer a check-in.</p>}
          {done.length > 0 && (
            <details>
              <summary>Done ({done.length})</summary>
              {list(done)}
            </details>
          )}
        </section>
      )}
    </>
  )
}
