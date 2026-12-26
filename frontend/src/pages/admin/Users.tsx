import { useState } from 'react'
import { listUsers, updateUser } from '../../api/admin'
import { DEMO } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { useView } from '../../auth/ViewContext'
import { useAuth } from '../../auth/AuthContext'
import { Card, PageHead, Source, Status } from '../../components/ui'

export default function Users() {
  const { user: me } = useAuth()
  const { view } = useView()
  const { data, error, reload } = useApi(listUsers, 'users')
  const [failed, setFailed] = useState('')
  const save = (id: number, patch: Parameters<typeof updateUser>[1]) => updateUser(id, patch).then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  return (
    <>
      <PageHead title="Users" source={DEMO && <Source kind="sample" />}>{DEMO && 'Click a teacher to see their account as they see it. '}Students don’t have accounts.</PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      {!data ? <Status error={error} /> : (
        <Card title={`${data.length} accounts`}><div className="scroll"><table>
          <thead><tr><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{data.map((u) => (
            <tr key={u.id}>
              <td>{DEMO && u.role === 'teacher' ? <button className="link" onClick={() => view(u.id)}>{u.email}</button> : u.email}</td>
              <td>{u.id === me!.id ? u.role : (
                <select aria-label={`Role of ${u.email}`} value={u.role} onChange={(e) => save(u.id, { role: e.target.value })}>
                  {['teacher', 'admin'].map((r) => <option key={r}>{r}</option>)}
                </select>
              )}</td>
              <td>{u.is_active ? 'Active' : <span className="muted">Deactivated</span>}</td>
              <td>{u.id !== me!.id && <button onClick={() => save(u.id, { is_active: !u.is_active })}>{u.is_active ? 'Deactivate' : 'Activate'}</button>}</td>
            </tr>
          ))}</tbody>
        </table></div></Card>
      )}
    </>
  )
}
