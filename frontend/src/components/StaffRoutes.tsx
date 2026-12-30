import type { ReactNode } from 'react'
import { Navigate, Outlet, Route, Routes } from 'react-router-dom'
import '../app.css'
import { useAuth } from '../auth/AuthContext'
import { useReadOnly } from '../auth/ViewContext'
import Imports from '../pages/admin/Imports'
import Questions from '../pages/admin/Questions'
import Users from '../pages/admin/Users'
import Guide from '../pages/Guide'
import NotFound from '../pages/NotFound'
import CheckinForm from '../pages/teacher/CheckinForm'
import CheckinPage from '../pages/teacher/CheckinPage'
import Checkins from '../pages/teacher/Checkins'
import Classes from '../pages/teacher/Classes'
import Help from '../pages/teacher/Help'
import Plans from '../pages/teacher/Plans'
import AppLayout from './AppLayout'

function Only({ role }: { role: string }) {
  return useAuth().user!.role === role ? <Outlet /> : <Navigate to="/" replace />
}

const HOME: Record<string, ReactNode> = { teacher: <Checkins />, admin: <Users /> }

function CanEdit() {
  return useReadOnly() ? <Navigate to="/" replace /> : <Outlet />
}

export default function StaffRoutes() {
  const role = useAuth().user!.role
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={HOME[role]} />
        <Route path="guide" element={<Guide />} />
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
  )
}
