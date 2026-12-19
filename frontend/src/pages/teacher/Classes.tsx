import { useState, type FormEvent } from 'react'
import { deleteClass, listClasses, saveClass } from '../../api/checkins'
import type { ClassRoom } from '../../api/types'
import { useApi } from '../../api/useApi'
import { Card, ConfirmButton, PageHead, Status } from '../../components/ui'
import { useReadOnly } from '../../auth/ViewContext'

function ClassForm({ room, onDone, onCancel }: { room?: ClassRoom; onDone: () => void; onCancel?: () => void }) {
  const [name, setName] = useState(room?.name ?? '')
  const [size, setSize] = useState(String(room?.size ?? 25))
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await saveClass({ name, size: Number(size) }, room?.id)
      setError('')
      if (!room) setName('')
      onDone()
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <form className="stack" onSubmit={submit}>
      <div className="filters">
        <label>Class name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="10-A" size={10} /></label>
        <label>Number of students<input type="number" value={size} onChange={(e) => setSize(e.target.value)} style={{ width: 130 }} /></label>
        <button className="primary">{room ? 'Save' : 'Add class'}</button>
        {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
      {error && <p role="alert" className="error">{error}</p>}
    </form>
  )
}

export default function Classes() {
  const readOnly = useReadOnly()
  const { data, error, reload } = useApi(listClasses, 'classes')
  const [editing, setEditing] = useState<number | null>(null)
  const [failed, setFailed] = useState('')
  const remove = (id: number) => deleteClass(id).then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  return (
    <>
      <PageHead title="Classes">A check-in never accepts more answers than the class has students.</PageHead>
      {!readOnly && <Card title="Add a class"><ClassForm onDone={reload} /></Card>}
      {failed && <p role="alert" className="error">{failed}</p>}
      {!data ? <Status error={error} /> : (
        <Card title="Classes in this account">
          {!data.length ? <p className="muted">No classes yet.</p> : (
            <div className="scroll"><table>
              <thead><tr><th>Class</th><th className="num">Students</th><th className="num">Check-ins</th>{!readOnly && <th>Actions</th>}</tr></thead>
              <tbody>{data.map((c) => (
                <tr key={c.id}>
                  {editing === c.id ? <td colSpan={4}><ClassForm room={c} onCancel={() => setEditing(null)} onDone={() => { setEditing(null); reload() }} /></td> : (
                    <>
                      <td>{c.name}</td><td className="num">{c.size}</td><td className="num">{c.checkins}</td>
                      {!readOnly && <td><div className="row">
                        <button onClick={() => setEditing(c.id)}>Edit</button>
                        <ConfirmButton question={`Delete ${c.name}?`} onConfirm={() => remove(c.id)}>Delete</ConfirmButton>
                      </div></td>}
                    </>
                  )}
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Card>
      )}
    </>
  )
}
