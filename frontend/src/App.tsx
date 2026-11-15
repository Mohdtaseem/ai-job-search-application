import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useAuthStore } from './stores/authStore'
import { Layout } from './components/Layout'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { ForgotPasswordPage } from './pages/ForgotPasswordPage'
import { ResetPasswordPage } from './pages/ResetPasswordPage'
import { KanbanDashboardPage as DashboardPage } from './pages/KanbanDashboardPage'
import { ProfilePage } from './pages/ProfilePage'
import { JobsPage } from './pages/JobsPage'
import { JobDetailPage } from './pages/JobDetailPage'
import { ApplicationsPage } from './pages/ApplicationsPage'
import { ApplicationDetailPage } from './pages/ApplicationDetailPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { JobSourcesPage } from './pages/JobSourcesPage'
import { AutoApplySettingsPage } from './pages/AutoApplySettingsPage'
import { OnboardingPage } from './pages/OnboardingPage'
import { api } from './lib/api'
import { hasSearchableProfile } from './lib/profileReadiness'

function HomeRoute() {
  const [destination, setDestination] = useState<'loading' | 'onboarding' | 'dashboard' | 'error'>('loading')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    api.get('/profiles')
      .then((response) => {
        if (active) setDestination(hasSearchableProfile(response.data) ? 'dashboard' : 'onboarding')
      })
      .catch((error) => {
        if (active) setDestination(error?.response?.status === 404 ? 'onboarding' : 'error')
      })
    return () => { active = false }
  }, [attempt])

  if (destination === 'loading') {
    return <div className="flex min-h-[60vh] items-center justify-center"><div className="loading-spinner" /></div>
  }
  if (destination === 'onboarding') return <Navigate to="/onboarding" replace />
  if (destination === 'error') {
    return (
      <div role="alert" className="mx-auto mt-12 max-w-xl rounded-xl border p-6 text-center">
        <p>We couldn’t load your candidate profile. Check your connection and try again.</p>
        <button className="mt-4 rounded-lg bg-primary-600 px-4 py-2 text-white" onClick={() => {
          setDestination('loading')
          setAttempt((value) => value + 1)
        }}>Retry</button>
      </div>
    )
  }
  return <DashboardPage />
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuthStore()

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent"></div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}

function AuthInitializer() {
  const checkAuth = useAuthStore((state) => state.checkAuth)

  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  return null
}

function App() {
  return (
    <>
      <AuthInitializer />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<HomeRoute />} />
          <Route path="onboarding" element={<OnboardingPage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="jobs" element={<JobsPage />} />
          <Route path="jobs/:jobId" element={<JobDetailPage />} />
          <Route path="job-sources" element={<JobSourcesPage />} />
          <Route path="auto-apply" element={<AutoApplySettingsPage />} />
          <Route path="applications" element={<ApplicationsPage />} />
          <Route path="applications/:applicationId" element={<ApplicationDetailPage />} />
          <Route path="documents" element={<DocumentsPage />} />
        </Route>
      </Routes>
    </>
  )
}

export default App
