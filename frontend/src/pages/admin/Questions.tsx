import { useState } from 'react'
import { updateQuestion } from '../../api/admin'
import { listQuestions } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Source, Status } from '../../components/ui'

export default function Questions() {
  const { data, error, reload } = useApi(listQuestions, 'bank')
  const [editing, setEditing] = useState<{ code: string; text: string } | null>(null)
  const [failed, setFailed] = useState('')
  const save = (code: string, patch: Parameters<typeof updateQuestion>[1]) =>
    updateQuestion(code, patch).then(() => { setEditing(null); setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  if (!data) return <Status error={error} />
  return (
    <>
      <PageHead title="Question bank" source={<Source kind="pisa" />}>
        Keep the meaning the same as in PISA, or the comparison with the world is no longer fair. A question that is switched off can’t be added to new check-ins.
      </PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      <Card title={`${data.filter((q) => q.active).length} of ${data.length} questions in use`}><div className="scroll"><table>
        <thead><tr><th>Topic</th><th>Question</th><th>PISA code</th><th>Actions</th></tr></thead>
        <tbody>{data.map((q) => (
          <tr key={q.code}>
            <td>{q.topic}</td>
            <td style={{ minWidth: 280 }} className={q.active ? undefined : 'muted'}>
              {editing?.code === q.code ? <textarea aria-label="Question text" value={editing.text} onChange={(e) => setEditing({ code: q.code, text: e.target.value })} /> : q.text}
            </td>
            <td className="small">{q.code}</td>
            <td><div className="row">
              {editing?.code === q.code ? (
                <><button className="primary" onClick={() => save(q.code, { text: editing.text })}>Save</button><button onClick={() => setEditing(null)}>Cancel</button></>
              ) : (
                <><button onClick={() => setEditing({ code: q.code, text: q.text })}>Edit</button><button onClick={() => save(q.code, { active: !q.active })}>{q.active ? 'Switch off' : 'Switch on'}</button></>
              )}
            </div></td>
          </tr>
        ))}</tbody>
      </table></div></Card>
    </>
  )
}
