import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import AppShell from './components/AppShell'
import ProtectedRoute from './components/ProtectedRoute'
import { Loading } from './components/Primitives'
import Login from './pages/Login'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const EmergencyRegistration = lazy(() => import('./pages/EmergencyRegistration'))
const PatientDetails = lazy(() => import('./pages/PatientDetails'))
const Patients = lazy(() => import('./pages/Patients'))
const Queue = lazy(() => import('./pages/Queue'))
const Reports = lazy(() => import('./pages/Reports'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))
const Staff = lazy(() => import('./pages/Staff'))
const DoctorDesk = lazy(() => import('./pages/DoctorDesk'))
const page = (Component) => <Suspense fallback={<Loading /> }><Component /></Suspense>

export default function App() {
  return <Routes><Route path="/login" element={<Login />} /><Route element={<ProtectedRoute />}><Route element={<AppShell />}>
    <Route index element={page(Dashboard)} /><Route path="queue" element={page(Queue)} /><Route path="patients" element={page(Patients)} /><Route path="patients/:id" element={page(PatientDetails)} />
    <Route element={<ProtectedRoute roles={['administrator', 'receptionist', 'triage_nurse']} />}><Route path="emergency/new" element={page(EmergencyRegistration)} /></Route>
    <Route element={<ProtectedRoute roles={['administrator', 'doctor']} />}><Route path="doctor" element={page(DoctorDesk)} /></Route>
    <Route element={<ProtectedRoute roles={['administrator', 'doctor', 'triage_nurse']} />}><Route path="reports" element={page(Reports)} /></Route>
    <Route element={<ProtectedRoute roles={['administrator']} />}><Route path="staff" element={page(Staff)} /><Route path="settings" element={page(SettingsPage)} /></Route>
  </Route></Route><Route path="*" element={<Navigate to="/" replace />} /></Routes>
}
