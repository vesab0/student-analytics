import { useState, type FormEvent } from 'react'
import { listQuestions, updateQuestion } from '../../api/admin'
import type { Question } from '../../api/types'
import { useApi } from '../../api/useApi'
import { Card, Modal, PageHead, Source, Status, EditButton } from '../../components/ui'

function QuestionForm({ question, onDone, onCancel }: { question: Question; onDone: () => void; onCancel: () => void }) {
  const [text, setText] = useState(question.text)
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await updateQuestion(question.code, { text })
      onDone()
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <form className="stack" onSubmit={submit}>
      <label>Question text<textarea value={text} onChange={(e) => setText(e.target.value)} /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button className="primary">Save</button>
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  )
}

export default function Questions() {
  const { data, error, reload } = useApi(listQuestions, 'bank')
  const [editing, setEditing] = useState<Question | null>(null)
  const [failed, setFailed] = useState('')
  const save = (code: string, patch: Parameters<typeof updateQuestion>[1]) =>
    updateQuestion(code, patch).then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  if (!data) return <Status error={error} />
  return (
    <>
      <PageHead title="Question bank" source={<Source kind="pisa" />}>
        Keep the meaning the same as in PISA, or the comparison with the world is no longer fair. A question that is switched off can’t be added to new check-ins.
      </PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      {editing && (
        <Modal title={`Edit question ${editing.code}`} onClose={() => setEditing(null)}>
          <QuestionForm question={editing} onCancel={() => setEditing(null)} onDone={() => { setEditing(null); reload() }} />
        </Modal>
      )}
      <Card title={`${data.filter((q) => q.active).length} of ${data.length} questions in use`}><div className="scroll"><table>
        <thead><tr><th>Topic</th><th>Question</th><th>PISA code</th><th>Actions</th></tr></thead>
        <tbody>{data.map((q) => (
          <tr key={q.code}>
            <td>{q.topic}</td>
            <td style={{ minWidth: 280 }} className={q.active ? undefined : 'muted'}>
              {q.text}
            </td>
            <td className="small">{q.code}</td>
            <td><div className="row">
              <EditButton label="Edit question" onClick={() => setEditing(q)} />
              <button onClick={() => save(q.code, { active: !q.active })}>{q.active ? 'Switch off' : 'Switch on'}</button>
            </div></td>
          </tr>
        ))}</tbody>
      </table></div></Card>
    </>
  )
}
