import { useState, type ReactNode } from 'react'
import { Navigate, Outlet, Route, Routes, useNavigate } from 'react-router-dom'
import { stopReplay } from '../api/checkins'
import '../app.css'
import { AuthContext, useAuth } from '../auth/AuthContext'
import { useReadOnly, ViewContext } from '../auth/ViewContext'
import AppLayout from '../components/AppLayout'
import Imports from '../pages/admin/Imports'
import Questions from '../pages/admin/Questions'
import Users from '../pages/admin/Users'
import NotFound from '../pages/NotFound'
import FollowUp from '../pages/student/FollowUp'
import Survey from '../pages/student/Survey'
import CheckinForm from '../pages/teacher/CheckinForm'
import CheckinPage from '../pages/teacher/CheckinPage'
import Checkins from '../pages/teacher/Checkins'
import Classes from '../pages/teacher/Classes'
import Help from '../pages/teacher/Help'
import Plans from '../pages/teacher/Plans'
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

function Only({ role }: { role: string }) {
  return useAuth().user!.role === role ? <Outlet /> : <Navigate to="/" replace />
}

const HOME: Record<string, ReactNode> = { teacher: <Checkins />, admin: <Users /> }

function CanEdit() {
  return useReadOnly() ? <Navigate to="/" replace /> : <Outlet />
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
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={HOME[shown.role]} />
          <Route element={<Only role="teacher" />}>
            <Route element={<CanEdit />}>
              <Route path="checkins/new" element={<CheckinForm />} />
              <Route path="checkins/:id/edit" element={<CheckinForm />} />
            </Route>
            <Route path="checkins/:id" element={<CheckinPage />} />
            <Route path="classes" element={<Classes />} />
            <Route path="plans" element={<Plans />} />
            <Route path="help" element={<Help />} />
          </Route>
          <Route element={<Only role="admin" />}>
            <Route path="questions" element={<Questions />} />
            <Route path="imports" element={<Imports />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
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
