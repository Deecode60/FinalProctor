import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'

const Register        = lazy(() => import('./pages/Register'))
const VerifyEmail     = lazy(() => import('./pages/VerifyEmail'))
const ChangeEmail     = lazy(() => import('./pages/ChangeEmail'))
const Login           = lazy(() => import('./pages/Login'))
const ForgotPassword  = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword   = lazy(() => import('./pages/ResetPassword'))
const MonitoringPage  = lazy(() => import('./monitoring/MonitoringPage'))
const ProctorDashboard = lazy(() => import('./pages/ProctorDashboard'))
const AdminDashboard   = lazy(() => import('./pages/AdminDashboard'))

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={null}>
        <Routes>
          <Route path="/register"           element={<Register />} />
          <Route path="/verify-email"       element={<VerifyEmail />} />
          <Route path="/change-email"       element={<ChangeEmail />} />
          <Route path="/login"              element={<Login />} />
          <Route path="/forgot-password"    element={<ForgotPassword />} />
          <Route path="/reset-password"     element={<ResetPassword />} />
          <Route path="/monitor/:sessionId" element={<MonitoringPage />} />
          <Route path="/dashboard/proctor"  element={<ProctorDashboard />} />
          <Route path="/dashboard/admin"    element={<AdminDashboard />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
