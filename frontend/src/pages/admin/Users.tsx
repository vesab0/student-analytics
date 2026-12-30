import { useState, type FormEvent } from 'react'
import { inviteUser, listUsers, updateUser } from '../../api/admin'
import { DEMO } from '../../api/mode'
import type { User } from '../../api/types'
import { useApi } from '../../api/useApi'
import { useView } from '../../auth/ViewContext'
import { useAuth } from '../../auth/AuthContext'
import { Card, Modal, PageHead, Select, Source, Status } from '../../components/ui'

function InviteModal({ onClose, onSent }: { onClose: () => void; onSent: (email: string) => void }) {
  const [role, setRole] = useState('teacher')
  const [email, setEmail] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function send(e: FormEvent) {
    e.preventDefault()
    if (email.toLowerCase() !== confirm.toLowerCase()) return setError('The email addresses do not match')
    setBusy(true)
    setError('')
    try {
      await inviteUser(email, role)
      onSent(email)
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <Modal title="Invite a user" onClose={onClose}>
      <p className="muted small">They get an email with a link to set their password.</p>
      <form className="stack" onSubmit={send}>
        <Select label="Role" value={role} options={[['teacher', 'Teacher'], ['admin', 'Admin']]} onChange={setRole} />
        <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        {/* Typed by hand, so a wrong address that was copied is not confirmed by copying it again. */}
        <label>Confirm email<input type="email" autoComplete="off" value={confirm} onChange={(e) => setConfirm(e.target.value)} onPaste={(e) => e.preventDefault()} onDrop={(e) => e.preventDefault()} required /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="row">
          <button type="button" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy}>{busy ? 'Sending…' : 'Send invite'}</button>
        </div>
      </form>
    </Modal>
  )
}

export default function Users() {
  const { user: me } = useAuth()
  const { view } = useView()
  const { data, error, reload } = useApi(listUsers, 'users')
  const [failed, setFailed] = useState('')
  const [inviting, setInviting] = useState(false)
  const [invited, setInvited] = useState('')
  const [pending, setPending] = useState<{ user: User; question: string; patch: Parameters<typeof updateUser>[1] } | null>(null)
  const save = (id: number, patch: Parameters<typeof updateUser>[1]) => updateUser(id, patch).then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  return (
    <>
      <PageHead title="Users" source={DEMO ? <Source kind="sample" /> : <button className="primary" onClick={() => { setInvited(''); setInviting(true) }}>Invite a user</button>}>{DEMO && 'Click a teacher to see their account as they see it. '}Students don’t have accounts.</PageHead>
      {failed && <p role="alert" className="error">{failed}</p>}
      {pending && (
        <Modal title={pending.question} onClose={() => setPending(null)}>
          <div className="row">
            <button onClick={() => setPending(null)}>Cancel</button>
            <button className="primary" onClick={() => { setPending(null); save(pending.user.id, pending.patch) }}>Yes, change</button>
          </div>
        </Modal>
      )}
      {invited && <p role="status">Invite sent to {invited}.</p>}
      {inviting && <InviteModal onClose={() => setInviting(false)} onSent={(email) => { setInviting(false); setInvited(email) }} />}
      {!data ? <Status error={error} /> : (
        <Card title={`${data.length} accounts`}><div className="scroll"><table>
          <thead><tr><th>Email</th><th>Role</th><th>Status</th></tr></thead>
          <tbody>{data.map((u) => (
            <tr key={u.id}>
              <td>{DEMO && u.role === 'teacher' ? <button className="link" onClick={() => view(u.id)}>{u.email}</button> : u.email}</td>
              <td>{u.id === me!.id ? u.role : (
                <select aria-label={`Role of ${u.email}`} value={u.role} onChange={(e) => setPending({ user: u, question: `Are you sure you want to make ${u.email} ${e.target.value === 'admin' ? 'an admin' : 'a teacher'}?`, patch: { role: e.target.value } })}>
                  <option value="teacher">teacher</option>
                  <option value="admin">admin</option>
                </select>
              )}</td>
              <td>{u.id === me!.id ? 'Active' : (
                <select aria-label={`Status of ${u.email}`} value={u.is_active ? 'active' : 'deactivated'} onChange={(e) => setPending({ user: u, question: `Are you sure you want to ${e.target.value === 'active' ? 'activate' : 'deactivate'} ${u.email}?`, patch: { is_active: e.target.value === 'active' } })}>
                  <option value="active">Active</option>
                  <option value="deactivated">Deactivated</option>
                </select>
              )}</td>
            </tr>
          ))}</tbody>
        </table></div></Card>
      )}
    </>
  )
}
