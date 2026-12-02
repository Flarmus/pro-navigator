import { Loader2 } from 'lucide-react'
import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import AppShell from './components/AppShell'
import { useAuth } from './lib/auth'
import GraphQuality from './pages/admin/GraphQuality'
import GraphExplorer from './pages/GraphExplorer'
import Landing from './pages/Landing'
import StudentDetail from './pages/counselor/StudentDetail'
import Students from './pages/counselor/Students'
import Placeholder from './pages/Placeholder'
import Assistant from './pages/student/Assistant'
import Hypotheses from './pages/student/Hypotheses'
import StudentRoutes from './pages/student/Routes'

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading)
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <Loader2 className="size-6 animate-spin text-brand-700" aria-label="Загрузка" />
      </div>
    )
  return user ? children : <Navigate to="/" replace />
}

function RoleHome() {
  const { user } = useAuth()
  switch (user?.role) {
    case 'student':
      return <Hypotheses />
    case 'counselor':
      return <Students />
    case 'partner':
      return <Placeholder title="Возможности организации" stage="6" />
    default:
      return <GraphQuality />
  }
}

export default function App() {
  const { user } = useAuth()
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/app" replace /> : <Landing />} />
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
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
