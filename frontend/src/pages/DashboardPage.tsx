import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import { Briefcase, FileText, ClipboardCheck, TrendingUp, ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { clsx } from 'clsx'
import { Badge } from '../components/ui/Badge'

interface DashboardStats {
  savedJobs: number
  applications: number
  documents: number
  avgMatchScore: number
  applicationsByStatus: Record<string, number>
}

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats>({
    savedJobs: 0,
    applications: 0,
    documents: 0,
    avgMatchScore: 0,
    applicationsByStatus: {},
  })
  const [recentJobs, setRecentJobs] = useState<any[]>([])
  const [recentApps, setRecentApps] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const fetchData = async () => {
      try {
        // Fetch stats from dedicated endpoint
        const statsRes = await api.get('/dashboard/stats')
        const statsData = statsRes.data

        // Fetch recent jobs and applications for the lists
        const [jobsRes, appsRes] = await Promise.all([
          api.get('/jobs/saved?limit=3'),
          api.get('/jobs/applications?limit=3'),
        ])

        const recentJobsData = jobsRes.data
        const recentAppsData = appsRes.data

        setStats({
          savedJobs: statsData.saved_jobs,
          applications: statsData.applications,
          documents: statsData.documents,
          avgMatchScore: statsData.avg_match_score,
          applicationsByStatus: statsData.applications_by_status,
        })

        setRecentJobs(recentJobsData)
        setRecentApps(recentAppsData)
        setError(null)
      } catch (err) {
        console.error('Failed to fetch dashboard data:', err)
        setError('Failed to load dashboard statistics')
      } finally {
        setLoading(false)
      }
    }

    fetchData()
  }, [])

  const statCards = [
    {
      name: 'Saved Jobs',
      value: stats.savedJobs,
      icon: Briefcase,
      variant: 'glass-blue' as const,
      iconBg: 'icon-bg-blue' as const,
      href: '/jobs',
    },
    {
      name: 'Applications',
      value: stats.applications,
      icon: FileText,
      variant: 'glass-purple' as const,
      iconBg: 'icon-bg-purple' as const,
      href: '/applications',
    },
    {
      name: 'Documents',
      value: stats.documents,
      icon: ClipboardCheck,
      variant: 'glass-green' as const,
      iconBg: 'icon-bg-green' as const,
      href: '/documents',
    },
    {
      name: 'Avg Match Score',
      value: `${stats.avgMatchScore}%`,
      icon: TrendingUp,
      variant: 'glass-yellow' as const,
      iconBg: 'icon-bg-yellow' as const,
      href: '/jobs',
    },
    // Application status breakdown
    {
      name: 'Submitted',
      value: stats.applicationsByStatus.submitted || 0,
      icon: ClipboardCheck,
      variant: 'glass-green' as const,
      iconBg: 'icon-bg-green' as const,
      href: '/applications?status=submitted',
    },
    {
      name: 'Interview',
      value: stats.applicationsByStatus.interview || 0,
      icon: Briefcase,
      variant: 'glass-purple' as const,
      iconBg: 'icon-bg-purple' as const,
      href: '/applications?status=interview',
    },
    {
      name: 'Offers',
      value: stats.applicationsByStatus.offer || 0,
      icon: TrendingUp,
      variant: 'glass-yellow' as const,
      iconBg: 'icon-bg-yellow' as const,
      href: '/applications?status=offer',
    },
  ]

  const getStatusColor = (status: string) => {
    const colors: Record<string, 'slate' | 'blue' | 'green' | 'purple' | 'yellow' | 'red'> = {
      draft: 'slate',
      ready_to_send: 'blue',
      submitted: 'green',
      interview: 'purple',
      offer: 'yellow',
      rejected: 'red',
      withdrawn: 'slate',
    }
    return colors[status] || 'slate'
  }

  const getScoreColor = (score: number | null) => {
    if (score === null) return 'text-slate-400'
    if (score >= 80) return 'text-green-600'
    if (score >= 60) return 'text-yellow-600'
    return 'text-red-600'
  }

  const getVerdictVariant = (verdict: string | null) => {
    const variants: Record<string, 'green' | 'blue' | 'yellow' | 'red' | 'slate'> = {
      strong_match: 'green',
      good_match: 'blue',
      weak_match: 'yellow',
      mismatch: 'red',
    }
    return variants[verdict || ''] || 'slate'
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="loading-spinner" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)' }}>
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <p className="text-red-500 mb-4">{error}</p>
            <button
              onClick={() => window.location.reload()}
              className="btn-primary"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)' }}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Dashboard</h1>
            <p className="page-description">Overview of your job search activity</p>
          </div>
        </div>

        {/* Stats Grid */}
        <div className="stats-grid">
          {statCards.map((stat, index) => (
            <Link key={stat.name} to={stat.href} className="block">
              <div className={`stat-card ${stat.variant} stagger-${index + 1}`}>
                <div className="flex items-center justify-between">
                  <div className="flex-1 min-w-0">
                    <p className="stat-label">{stat.name}</p>
                    <p className="stat-value">{stat.value}</p>
                  </div>
                  <div className={`${stat.iconBg} icon-wrapper`}>
                    <stat.icon className="h-6 w-6" style={{ color: 'inherit' }} />
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>

        {/* Recent Saved Jobs & Applications */}
        <div className="content-grid">
          <Card variant="glass-panel" hoverable>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Recent Saved Jobs</CardTitle>
                  <CardDescription>Your latest tracked positions</CardDescription>
                </div>
                <Link to="/jobs" className="text-sm font-medium" style={{ color: 'var(--accent-blue)' }}>
                  View all <ArrowRight className="h-4 w-4 inline" style={{ color: 'inherit', verticalAlign: 'middle' }} />
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {recentJobs.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-state-icon icon-bg-slate">
                    <Briefcase className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                  </div>
                  <h3 className="empty-state-title">No saved jobs yet</h3>
                  <p className="empty-state-description">Save your first job to get AI match scores and start tracking</p>
                  <Link to="/jobs" className="btn-primary btn-sm">
                    Save your first job
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {recentJobs.map((job) => (
                    <Link key={job.id} to={`/jobs/${job.id}`} className="block">
                      <div className="p-4 glass-subtle rounded-xl transition-all hover:glass-panel">
                        <div className="flex-1 min-w-0">
                          <h4 className="font-medium truncate" style={{ color: 'var(--text-primary)' }}>{job.job?.title || 'Unknown'}</h4>
                          <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>{job.job?.company || 'Unknown'}</p>
                          <div className="flex items-center gap-2 mt-2">
                            {job.overall_score !== null && (
                              <Badge variant="slate" className={clsx('text-sm font-medium', getScoreColor(job.overall_score))}>
                                {job.overall_score}%
                              </Badge>
                            )}
                            {job.verdict && (
                              <Badge variant={getVerdictVariant(job.verdict)} className="text-xs">
                                {job.verdict.replace('_', ' ')}
                              </Badge>
                            )}
                          </div>
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Recent Applications */}
          <Card variant="glass-panel" hoverable>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Recent Applications</CardTitle>
                  <CardDescription>Your latest job applications</CardDescription>
                </div>
                <Link to="/applications" className="text-sm font-medium" style={{ color: 'var(--accent-blue)' }}>
                  View all <ArrowRight className="h-4 w-4 inline" style={{ color: 'inherit', verticalAlign: 'middle' }} />
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {recentApps.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-state-icon icon-bg-slate">
                    <FileText className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                  </div>
                  <h3 className="empty-state-title">No applications yet</h3>
                  <p className="empty-state-description">Create your first application from a saved job</p>
                  <Link to="/applications" className="btn-primary btn-sm">
                    Create your first application
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {recentApps.map((app) => (
                    <Link key={app.id} to={`/applications/${app.id}`} className="block">
                      <div className="flex items-center justify-between gap-4 p-4 glass-subtle rounded-xl transition-all hover:glass-panel">
                        <div className="flex-1 min-w-0">
                          <h4 className="font-medium truncate" style={{ color: 'var(--text-primary)' }}>{app.job?.title || 'Unknown'}</h4>
                          <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>{app.job?.company || 'Unknown'}</p>
                        </div>
                        <Badge variant={getStatusColor(app.status) as any} className="text-xs px-3 py-1">
                          {app.status.replace('_', ' ')}
                        </Badge>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}