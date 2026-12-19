import { useState } from 'react'
import { deleteHelp, listHelp, setHelpStatus } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { Card, ConfirmButton, PageHead, Stat, Status, Tag } from '../../components/ui'
import { date, plural } from '../../format'

export default function Help() {
  const { data, error, reload } = useApi(listHelp, 'help', 2000)
  const [failed, setFailed] = useState('')
  const run = (action: Promise<void>) => void action.then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  return (
    <>
      <PageHead title="Help requests">Students who asked to talk with {data && !data.requests ? 'this teacher' : 'you'}. Their survey answers stay anonymous and can’t be opened from here.</PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      {!data ? <Status error={error} /> : !data.requests ? (
        <Card title={plural(data.counts.new + data.counts.talked + data.counts.done, 'request')}>
          <div className="stats" style={{ border: 0, padding: 0 }}>
            <Stat label="New" value={data.counts.new} /><Stat label="Talked to" value={data.counts.talked} /><Stat label="Done" value={data.counts.done} />
          </div>
          <p className="muted">Names and messages are only for the teacher. That is what students were told when they wrote them.</p>
        </Card>
      ) : !data.requests.length ? <Card title="No requests"><p className="muted">Students can ask for a talk after they answer a check-in.</p></Card> : (
        <Card title={plural(data.counts.new, 'new request')}>
          <ul className="compare">{data.requests.map(({ request: r, classroom }) => (
            <li key={r.id} style={{ display: 'block' }}>
              <div className="stack">
                <div>
                  <p><strong>{r.name}</strong>, {classroom}</p>
                  <p>{r.topic}{r.message && `: “${r.message}”`}</p>
                  <p className="muted small">{date(r.date)}</p>
                </div>
                <div className="row">
                  <Tag kind={r.status} />
                  {r.status === 'new' && <button onClick={() => run(setHelpStatus(r.id, 'talked'))}>Mark as talked to</button>}
                  {r.status === 'talked' && <button onClick={() => run(setHelpStatus(r.id, 'done'))}>Mark as done</button>}
                  {r.status === 'done' && <button onClick={() => run(setHelpStatus(r.id, 'talked'))}>Reopen</button>}
                  <ConfirmButton question="Delete this request?" onConfirm={() => run(deleteHelp(r.id))}>Delete</ConfirmButton>
                </div>
              </div>
            </li>
          ))}</ul>
        </Card>
      )}
    </>
  )
}
