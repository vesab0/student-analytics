import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'
import { useAuth } from '../auth/AuthContext'
import AuthForm from './AuthForm'

export default function SignUp() {
  const token = useLocation().hash.slice(1)
  const { login } = useAuth()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')

  async function create() {
    if (password !== repeat) throw new Error('The passwords do not match')
    const { email } = await authApi.acceptInvite(token, password)
    await login({ email, password })
    navigate('/guide')
  }

  return (
    <AuthForm title="Set your password" submitLabel="Create account" disabled={!token} onSubmit={create}
      footer={<>Already set it? <Link to="/login">Log in</Link></>}>
      <input type="password" autoComplete="new-password" placeholder="Password (at least 8 characters)" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} maxLength={128} required />
      <input type="password" autoComplete="new-password" placeholder="Repeat password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required />
    </AuthForm>
  )
}
