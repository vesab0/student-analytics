import { useState } from 'react'
import { listQuestions, updateQuestion } from '../../api/admin'
import type { Question } from '../../api/types'
import { useAction } from '../../api/useAction'
import { useApi } from '../../api/useApi'
import { Card, EditButton, ErrorMessage, Form, Modal, PageHead, Source, Status } from '../../components/ui'

function QuestionForm({ question, onDone, onCancel }: { question: Question; onDone: () => void; onCancel: () => void }) {
  const [text, setText] = useState(question.text)
  return (
    <Form submitLabel="Save" onCancel={onCancel} onSubmit={() => updateQuestion(question.code, { text }).then(onDone)}>
      <label>Question text<textarea value={text} onChange={(e) => setText(e.target.value)} /></label>
    </Form>
  )
}

export default function Questions() {
  const { data, error, reload } = useApi(listQuestions, 'bank')
  const [editing, setEditing] = useState<Question | null>(null)
  const { error: failed, run } = useAction(reload)
  if (!data) return <Status error={error} />
  return (
    <>
      <PageHead title="Question bank" source={<Source kind="pisa" />}>
        Keep the meaning the same as in PISA, or the comparison with the world is no longer fair. A question that is switched off can’t be added to new check-ins.
      </PageHead>
      <ErrorMessage text={failed} />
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
              <button onClick={() => run(updateQuestion(q.code, { active: !q.active }))}>{q.active ? 'Switch off' : 'Switch on'}</button>
            </div></td>
          </tr>
        ))}</tbody>
      </table></div></Card>
    </>
  )
}
