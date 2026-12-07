import { Navigate, Route, Routes } from 'react-router-dom'
import Shell from './components/Shell'
import { getToken } from './lib/api'
import Landing from './pages/Landing'
import Auth from './pages/Auth'
import Dashboard from './pages/Dashboard'
import Documents from './pages/Documents'
import Agents from './pages/Agents'
import Evidence from './pages/Evidence'
import Questionnaire from './pages/Questionnaire'
import Analytics from './pages/Analytics'
import Conflicts from './pages/Conflicts'
import Compliance from './pages/Compliance'
import Reports from './pages/Reports'
import Audit from './pages/Audit'

const Guard = ({ children }: { children: JSX.Element }) => (getToken() ? children : <Navigate to="/login" replace />)

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Auth mode="login" />} />
      <Route path="/register" element={<Auth mode="register" />} />
      <Route element={<Guard><Shell /></Guard>}>
        <Route path="/app" element={<Dashboard />} />
        <Route path="/app/documents" element={<Documents />} />
        <Route path="/app/agents" element={<Agents />} />
        <Route path="/app/evidence" element={<Evidence />} />
        <Route path="/app/questionnaire" element={<Questionnaire />} />
        <Route path="/app/analytics" element={<Analytics />} />
        <Route path="/app/conflicts" element={<Conflicts />} />
        <Route path="/app/compliance" element={<Compliance />} />
        <Route path="/app/reports" element={<Reports />} />
        <Route path="/app/audit" element={<Audit />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
