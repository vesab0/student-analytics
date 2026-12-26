import { NavLink, Outlet } from 'react-router-dom'
import { DEMO } from '../api/mode'
import { useView } from '../auth/ViewContext'
import { useAuth } from '../auth/AuthContext'

const NAV: Record<string, [string, string][]> = {
  teacher: [['/', 'Check-ins'], ['/classes', 'Classes'], ['/plans', 'Action plans'], ['/help', 'Help requests']],
  admin: [['/', 'Users'], ['/questions', 'Question bank'], ['/imports', 'PISA import']],
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const { viewing, stop } = useView()
  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">Class Check-in</div>
        <nav>
          {NAV[user!.role].map(([to, text]) => <NavLink key={to} to={to} end={to === '/'}>{text}</NavLink>)}
        </nav>
        <div className="account small">
          <span className="muted">{user!.email}</span>
          {!viewing && <button onClick={logout}>{DEMO ? 'Switch role' : 'Log out'}</button>}
        </div>
      </aside>
      <main className="main">
        {viewing && (
          <div className="demo-controls" role="status">
            <span>You are looking at the account of <strong>{user!.email}</strong>. You can’t change anything here.</span>
            <button onClick={stop}>Back to admin</button>
          </div>
        )}
        <Outlet />
        <footer className="demo-note">
          {DEMO && 'Demo without a backend: everything is saved in this browser only. '}Comparison data: OECD (2026), PISA 2025 Database.
        </footer>
      </main>
    </div>
  )
}
