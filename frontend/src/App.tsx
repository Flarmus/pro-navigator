import { Loader2 } from 'lucide-react'
import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import AppShell from './components/AppShell'
import ScrollToTop from './components/ScrollToTop'
import { useAuth } from './lib/auth'
import AuditLog from './pages/admin/AuditLog'
import GraphQuality from './pages/admin/GraphQuality'
import Moderation from './pages/admin/Moderation'
import Users from './pages/admin/Users'
import GraphExplorer from './pages/GraphExplorer'
import Landing from './pages/Landing'
import Login from './pages/Login'
import { ForgotPassword, ResetPassword } from './pages/PasswordReset'
import Privacy from './pages/Privacy'
import Profile from './pages/Profile'
import Register from './pages/Register'
import StudentDetail from './pages/counselor/StudentDetail'
import Students from './pages/counselor/Students'
import PartnerDashboard from './pages/partner/Dashboard'
import PartnerImport from './pages/partner/Import'
import OpportunityForm from './pages/partner/OpportunityForm'
import Assistant from './pages/student/Assistant'
import Hypotheses from './pages/student/Hypotheses'
import StudentRoutes from './pages/student/Routes'

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading)
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <Loader2 className="size-6 animate-spin text-slate-400" aria-label="Загрузка" />
      </div>
    )
  return user ? children : <Navigate to="/login" replace />
}

function RoleHome() {
  const { user } = useAuth()
  switch (user?.role) {
    case 'student':
      return <Hypotheses />
    case 'counselor':
      return <Students />
    case 'partner':
      return <PartnerDashboard />
    default:
      return <GraphQuality />
  }
}

export default function App() {
  const { user } = useAuth()
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={user ? <Navigate to="/app" replace /> : <Landing />} />
        <Route path="/login" element={user ? <Navigate to="/app" replace /> : <Login />} />
        <Route path="/register" element={user ? <Navigate to="/app" replace /> : <Register />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route
          path="/app"
          element={
            <RequireAuth>
              <AppShell />
            </RequireAuth>
          }
        >
          <Route index element={<RoleHome />} />
          <Route path="routes" element={<StudentRoutes />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="graph" element={<GraphExplorer />} />
          <Route path="students/:id" element={<StudentDetail />} />
          <Route path="opportunities/new" element={<OpportunityForm />} />
          <Route path="opportunities/:id" element={<OpportunityForm />} />
          <Route path="import" element={<PartnerImport />} />
          <Route path="moderation" element={<Moderation />} />
          <Route path="users" element={<Users />} />
          <Route path="audit" element={<AuditLog />} />
          <Route path="profile" element={<Profile />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}
