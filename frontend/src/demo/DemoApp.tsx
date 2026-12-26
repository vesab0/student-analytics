import { useState } from 'react'
import { Route, Routes, useNavigate } from 'react-router-dom'
import { stopReplay } from '../api/checkins'
import '../app.css'
import { AuthContext } from '../auth/AuthContext'
import { ViewContext } from '../auth/ViewContext'
import StaffRoutes from '../components/StaffRoutes'
import FollowUp from '../pages/student/FollowUp'
import Survey from '../pages/student/Survey'
import { read, resetDemo, session } from './store'

const ROLES: [email: string, title: string, text: string][] = [
  ['arta@example.com', 'Teacher', 'Two classes, one finished check-in and one ready to open'],
  ['admin@example.com', 'Admin', 'Users, question bank and the PISA import report'],
]

function RolePicker({ onPick }: { onPick: (email: string) => void }) {
  const [wasReset, setWasReset] = useState(false)
  const { users } = read()
  return (
    <main className="picker">
      <div>
        <h1>Class Check-in demo</h1>
        <p className="muted">Pick a role. Students don’t need one: they open the link a teacher shares.</p>
      </div>
      <ul>
        {ROLES.map(([email, title, text]) => {
          const active = users.find((u) => u.email === email)!.is_active
          return (
            <li key={email}>
              <button disabled={!active} onClick={() => onPick(email)}>
                <strong>{title}</strong>
                <span className="muted small">{active ? text : 'This account was deactivated by the admin'}</span>
              </button>
            </li>
          )
        })}
      </ul>
      <div className="row">
        <button onClick={() => { resetDemo(); setWasReset(true) }}>Reset the demo</button>
        {wasReset && <span role="status" className="muted small">Everything is back to the start.</span>}
      </div>
    </main>
  )
}

function Staff() {
  const [user, setUser] = useState(session.get)
  const [viewed, setViewed] = useState(session.viewing)
  const navigate = useNavigate()
  const pick = async (email: string) => {
    const found = read().users.find((u) => u.email === email)!
    session.set(found.id)
    setUser(found)
    navigate('/')
  }
  const logout = async () => {
    stopReplay()
    session.view(null)
    session.set(null)
    setViewed(null)
    setUser(null)
  }
  const look = (id: number | null) => {
    session.view(id)
    setViewed(session.viewing())
    navigate('/')
  }
  if (!user) return <RolePicker onPick={pick} />
  const shown = viewed ?? user
  return (
    <ViewContext value={{ viewing: viewed !== null, view: look, stop: () => look(null) }}>
    <AuthContext value={{ user: shown, loading: false, login: (c) => pick(c.email), logout }}>
      <StaffRoutes />
    </AuthContext>
    </ViewContext>
  )
}

export default function DemoApp() {
  return (
    <Routes>
      <Route path="/s/:token" element={<Survey />} />
      <Route path="/f/:token" element={<FollowUp />} />
      <Route path="*" element={<Staff />} />
    </Routes>
  )
}
