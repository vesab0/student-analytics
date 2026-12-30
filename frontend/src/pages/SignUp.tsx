import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'
import { useAuth } from '../auth/AuthContext'

export default function SignUp() {
  const token = useLocation().hash.slice(1)
  const { login } = useAuth()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handle(e: FormEvent) {
    e.preventDefault()
    if (password !== repeat) return setError('The passwords do not match')
    setBusy(true)
    setError('')
    try {
      const { email } = await authApi.acceptInvite(token, password)
      await login({ email, password })
      navigate('/guide')
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <>
      <form onSubmit={handle} style={{ display: 'grid', gap: 8, maxWidth: 320, margin: '10vh auto' }}>
        <h1>Set your password</h1>
        <input type="password" autoComplete="new-password" placeholder="Password (at least 8 characters)" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} maxLength={128} required />
        <input type="password" autoComplete="new-password" placeholder="Repeat password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required />
        {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
        <button disabled={busy || !token}>Create account</button>
      </form>
      <p style={{ textAlign: 'center' }}>
        Already set it? <Link to="/login">Log in</Link>
      </p>
    </>
  )
}
