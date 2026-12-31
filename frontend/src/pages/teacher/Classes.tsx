import { useState } from 'react'
import { Link } from 'react-router-dom'
import { deleteClass, listClasses, saveClass } from '../../api/checkins'
import type { ClassRoom } from '../../api/types'
import { useAction } from '../../api/useAction'
import { useApi } from '../../api/useApi'
import { Card, DeleteButton, EditButton, ErrorMessage, Form, Modal, PageHead, Status } from '../../components/ui'
import { useReadOnly } from '../../auth/ViewContext'

function ClassForm({ room, onDone, onCancel }: { room?: ClassRoom; onDone: () => void; onCancel: () => void }) {
  const [name, setName] = useState(room?.name ?? '')
  const [size, setSize] = useState(String(room?.size ?? 25))
  return (
    <Form submitLabel={room ? 'Save' : 'Add class'} onCancel={onCancel} onSubmit={() => saveClass({ name, size: Number(size) }, room?.id).then(onDone)}>
      <div className="filters">
        <label>Class name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="10-A" size={10} /></label>
        <label>Number of students<input type="number" value={size} onChange={(e) => setSize(e.target.value)} style={{ width: 130 }} /></label>
      </div>
    </Form>
  )
}

export default function Classes() {
  const readOnly = useReadOnly()
  const { data, error, reload } = useApi(listClasses, 'classes')
  const [editing, setEditing] = useState<ClassRoom | 'new' | null>(null)
  const { error: failed, run } = useAction(reload)
  const close = () => setEditing(null)
  return (
    <>
      <PageHead title="Classes" source={!readOnly && <button className="primary" onClick={() => setEditing('new')}>Add class</button>}>
        A check-in never accepts more answers than the class has students.
      </PageHead>
      {editing && (
        <Modal title={editing === 'new' ? 'Add a class' : `Edit ${editing.name}`} onClose={close}>
          <ClassForm room={editing === 'new' ? undefined : editing} onCancel={close} onDone={() => { close(); reload() }} />
        </Modal>
      )}
      <ErrorMessage text={failed} />
      {!data ? <Status error={error} /> : (
        <Card title="Classes in this account">
          {!data.length ? <p className="muted">No classes yet.</p> : (
            <div className="scroll"><table>
              <thead><tr><th>Class</th><th className="num">Students</th><th className="num">Check-ins</th>{!readOnly && <th>Actions</th>}</tr></thead>
              <tbody>{data.map((c) => (
                <tr key={c.id}>
                  <td><Link to={`/?class=${c.id}`}>{c.name}</Link></td><td className="num">{c.size}</td><td className="num">{c.checkins}</td>
                  {!readOnly && <td><div className="row">
                    <EditButton label={`Edit ${c.name}`} onClick={() => setEditing(c)} />
                    <DeleteButton label={`Delete ${c.name}`} question={`Delete ${c.name}?`} onConfirm={() => run(deleteClass(c.id))} />
                  </div></td>}
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Card>
      )}
    </>
  )
}
