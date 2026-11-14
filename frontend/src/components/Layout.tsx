import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { useAuthStore } from '../stores/authStore'
import { LogOut, User, Briefcase, FileText, LayoutDashboard, Settings, Database, Zap, Menu, X } from 'lucide-react'
import { clsx } from 'clsx'

export function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const navigation = [
    { name: 'Dashboard', href: '/', icon: LayoutDashboard },
    { name: 'Jobs', href: '/jobs', icon: Briefcase },
    { name: 'Job Sources', href: '/job-sources', icon: Database },
    { name: 'Auto-Apply', href: '/auto-apply', icon: Zap },
    { name: 'Applied Jobs', href: '/applications', icon: FileText },
    { name: 'Documents', href: '/documents', icon: FileText },
    { name: 'Profile', href: '/profile', icon: Settings },
  ]

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-50 hidden w-64 glass-sidebar border-r border-white/50 lg:block">
        <div className="flex h-16 items-center justify-center px-4 border-b border-white/40">
          <h1 className="text-xl font-bold" style={{ color: 'var(--text-primary)' }}>AI Job Search</h1>
        </div>
        <nav className="p-4 space-y-1">
          {navigation.map((item) => (
            <NavLink
              key={item.name}
              to={item.href}
              className={({ isActive }) =>
                clsx(
                  'sidebar-nav-item',
                  isActive && 'active'
                )
              }
            >
              <item.icon className="h-5 w-5 flex-shrink-0" style={{ color: 'inherit' }} />
              {item.name}
            </NavLink>
          ))}
        </nav>
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-white/40">
          <div className="sidebar-user-section">
            <div className="flex items-center gap-3">
              <div className="sidebar-user-avatar">
                <User className="h-5 w-5" style={{ color: 'inherit' }} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>{user?.full_name || user?.email}</p>
                <p className="text-xs truncate" style={{ color: 'var(--text-tertiary)' }}>{user?.email}</p>
              </div>
              <button
                onClick={handleLogout}
                className="p-2 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-white/50 transition-colors"
                title="Logout"
              >
                <LogOut className="h-5 w-5" />
              </button>
            </div>
          </div>
        </div>
      </aside>

      <header className="mobile-app-header sticky top-0 z-40 flex items-center justify-between px-4 lg:hidden">
        <div className="flex min-w-0 items-center gap-3">
          <div className="sidebar-user-avatar h-9 w-9 flex-shrink-0"><Briefcase className="h-5 w-5" /></div>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold" style={{ color: 'var(--text-primary)' }}>AI Job Search</p>
            <p className="truncate text-xs" style={{ color: 'var(--text-tertiary)' }}>{user?.full_name || user?.email}</p>
          </div>
        </div>
        <button
          type="button"
          className="rounded-xl p-2.5 transition-colors hover:bg-white/70"
          onClick={() => setMobileNavOpen((open) => !open)}
          aria-label={mobileNavOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileNavOpen}
          aria-controls="mobile-navigation"
        >
          {mobileNavOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {mobileNavOpen && (
        <>
          <button
            type="button"
            className="fixed inset-0 z-40 bg-slate-900/30 backdrop-blur-sm lg:hidden"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation menu"
          />
          <nav id="mobile-navigation" className="mobile-navigation fixed inset-y-0 right-0 z-50 w-[min(19rem,88vw)] overflow-y-auto border-l border-white/60 p-4 shadow-2xl lg:hidden" aria-label="Main navigation">
            <div className="mb-5 flex items-center justify-between border-b border-white/60 pb-4">
              <div className="flex min-w-0 items-center gap-3">
                <div className="sidebar-user-avatar h-10 w-10 flex-shrink-0"><User className="h-5 w-5" /></div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>{user?.full_name || user?.email}</p>
                  <p className="truncate text-xs" style={{ color: 'var(--text-tertiary)' }}>{user?.email}</p>
                </div>
              </div>
              <button type="button" className="rounded-lg p-2 hover:bg-white/60" onClick={() => setMobileNavOpen(false)} aria-label="Close navigation menu"><X className="h-5 w-5" /></button>
            </div>
            <div className="space-y-1">
              {navigation.map((item) => (
                <NavLink key={item.name} to={item.href} onClick={() => setMobileNavOpen(false)} className={({ isActive }) => clsx('sidebar-nav-item', isActive && 'active')}>
                  <item.icon className="h-5 w-5 flex-shrink-0" />
                  {item.name}
                </NavLink>
              ))}
            </div>
            <button type="button" onClick={handleLogout} className="mt-5 flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-sm font-medium text-slate-600 transition-colors hover:bg-white/70">
              <LogOut className="h-5 w-5" /> Sign out
            </button>
          </nav>
        </>
      )}

      <main className="min-h-screen min-w-0 lg:ml-64">
        <div className="min-w-0 p-3 sm:p-4 lg:p-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
