import { Route, Routes } from 'react-router-dom'
import './app.css'
import ProtectedRoute from './components/ProtectedRoute'
import StaffRoutes from './components/StaffRoutes'
import Login from './pages/Login'
import Register from './pages/Register'
import FollowUp from './pages/student/FollowUp'
import Survey from './pages/student/Survey'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/s/:token" element={<Survey />} />
      <Route path="/f/:token" element={<FollowUp />} />
      <Route element={<ProtectedRoute />}>
        <Route path="*" element={<StaffRoutes />} />
      </Route>
    </Routes>
  )
}
