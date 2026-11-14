import { useEffect, useState, useMemo, useCallback } from 'react'
import { ArrowRight, LayoutDashboard, Kanban, BarChart2, Clock, FileText, ClipboardCheck, TrendingUp, Send, Briefcase, Award, Plus, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { ApplicationKanban } from '../components/kanban'
import { ActivityFeed, PipelineFunnel, SavedViews } from '../components/dashboard'
import type { Application, SavedJob, GeneratedDocument } from '../types'

interface DashboardStats {
  savedJobs: number
  applications: number
  documents: number
  avgMatchScore: number
  applicationsByStatus: Record<string, number>
}

interface KanbanFilters {
  search: string
  dateFrom: string
  dateTo: string
  minScore: string
  company: string
  statuses: string[]
}

const getScoreColor = (score: number | null) => {
  if (score === null) return 'var(--accent-slate)'
  if (score >= 80) return 'var(--accent-green)'
  if (score >= 60) return 'var(--accent-yellow)'
  return 'var(--accent-red)'
}

const getVerdictColor = (verdict: string | null) => {
  const colors: Record<string, string> = {
    strong_match: 'var(--accent-green-bg)',
    good_match: 'var(--accent-blue-bg)',
    weak_match: 'var(--accent-yellow-bg)',
    mismatch: 'var(--accent-red-bg)',
  }
  const textColors: Record<string, string> = {
    strong_match: 'var(--accent-green)',
    good_match: 'var(--accent-blue)',
    weak_match: 'var(--accent-yellow)',
    mismatch: 'var(--accent-red)',
  }
  return { bg: colors[verdict || ''] || 'var(--accent-slate-bg)', text: textColors[verdict || ''] || 'var(--accent-slate)' }
}

const getStatusColor = (status: string) => {
  const colors: Record<string, string> = {
    draft: 'var(--accent-slate-bg)',
    ready_to_send: 'var(--accent-blue-bg)',
    submitted: 'var(--accent-green-bg)',
    interview: 'var(--accent-purple-bg)',
    offer: 'var(--accent-yellow-bg)',
    rejected: 'var(--accent-red-bg)',
    withdrawn: 'var(--accent-slate-bg)',
  }
  const textColors: Record<string, string> = {
    draft: 'var(--accent-slate)',
    ready_to_send: 'var(--accent-blue)',
    submitted: 'var(--accent-green)',
    interview: 'var(--accent-purple)',
    offer: 'var(--accent-yellow)',
    rejected: 'var(--accent-red)',
    withdrawn: 'var(--accent-slate)',
  }
  return { bg: colors[status] || 'var(--accent-slate-bg)', text: textColors[status] || 'var(--accent-slate)' }
}

export function KanbanDashboardPage() {
  const [activeTab, setActiveTab] = useState<'kanban' | 'pipeline' | 'activity'>('kanban')

  // Data state
  const [stats, setStats] = useState<DashboardStats>({
    savedJobs: 0,
    applications: 0,
    documents: 0,
    avgMatchScore: 0,
    applicationsByStatus: {},
  })
  const [recentJobs, setRecentJobs] = useState<SavedJob[]>([])
  const [recentApps, setRecentApps] = useState<Application[]>([])
  const [allApplications, setAllApplications] = useState<Application[]>([])
  const [allSavedJobs, setAllSavedJobs] = useState<SavedJob[]>([])
  const [allDocuments, setAllDocuments] = useState<GeneratedDocument[]>([])
  const [loading, setLoading] = useState(true)

  // Filter state
  const [filters, setFilters] = useState<KanbanFilters>({
    search: '',
    dateFrom: '',
    dateTo: '',
    minScore: '',
    company: '',
    statuses: [],
  })

  // Fetch dashboard data - extracted for reuse by event listener
  const fetchData = useCallback(async () => {
    try {
      // Fetch stats from dedicated endpoint (correct total counts)
      const statsRes = await api.get('/dashboard/stats')
      const statsData = statsRes.data

      // Set stats IMMEDIATELY - don't let secondary fetches block the dashboard display
      setStats({
        savedJobs: statsData.saved_jobs,
        applications: statsData.applications,
        documents: statsData.documents,
        avgMatchScore: statsData.avg_match_score,
        applicationsByStatus: statsData.applications_by_status,
      })

      // Fetch recent jobs and applications for the lists (non-blocking for stats)
      try {
        const [jobsRes, appsRes, allAppsRes] = await Promise.all([
          api.get('/jobs/saved?limit=3'),
          api.get('/jobs/applications?limit=3'),
          api.get('/jobs/applications?limit=100'), // Backend max is 100
        ])

        const recentJobs = jobsRes.data
        const recentApps = appsRes.data
        const allApps = allAppsRes.data

        setRecentJobs(recentJobs.slice(0, 3))
        setRecentApps(recentApps.slice(0, 3))
        setAllApplications(allApps)
      } catch (error) {
        console.error('Failed to fetch recent jobs/applications:', error)
      }

      // Fetch all saved jobs and documents for activity feed (non-blocking for stats)
      try {
        const [allJobsRes, allDocsRes] = await Promise.all([
          api.get('/jobs/saved?limit=100'), // Backend max is 100
          api.get('/documents?limit=100'),  // Backend max is 100
        ])

        setAllSavedJobs(allJobsRes.data)
        setAllDocuments(allDocsRes.data)
      } catch (error) {
        console.error('Failed to fetch all jobs/documents for activity feed:', error)
      }
    } catch (error) {
      console.error('Failed to fetch dashboard stats:', error)
    } finally {
      setLoading(false)
    }
  }, [])

  // Initial data fetch
  useEffect(() => {
    fetchData()
  }, [fetchData])

  // Listen for dashboard stats invalidation event (e.g., after document deletion)
  useEffect(() => {
    const handleStatsInvalidated = () => {
      console.log('[Dashboard] Stats invalidated event received, refetching...')
      fetchData()
    }

    window.addEventListener('dashboard-stats-invalidated', handleStatsInvalidated)
    return () => {
      window.removeEventListener('dashboard-stats-invalidated', handleStatsInvalidated)
    }
  }, [fetchData])

  // Create savedJobMap for quick lookup
  const savedJobMap = useMemo(() => {
    return new Map(allSavedJobs.map(sj => [sj.job_id, sj]))
  }, [allSavedJobs])

  // Apply filters to get filtered applications for pipeline/activity
  const filteredApplications = useMemo(() => {
    return allApplications.filter((app) => {
      if (filters.search) {
        const searchLower = filters.search.toLowerCase()
        const title = app.job?.title?.toLowerCase() || ''
        const company = app.job?.company?.toLowerCase() || ''
        if (!title.includes(searchLower) && !company.includes(searchLower)) return false
      }
      if (filters.company && app.job?.company) {
        if (!app.job.company.toLowerCase().includes(filters.company.toLowerCase())) return false
      }
      if (filters.dateFrom && app.created_at) {
        if (new Date(app.created_at) < new Date(filters.dateFrom)) return false
      }
      if (filters.dateTo && app.created_at) {
        if (new Date(app.created_at) > new Date(filters.dateTo)) return false
      }
      if (filters.minScore && app.job?.id) {
        const savedJob = savedJobMap.get(app.job_id)
        if (!savedJob || savedJob.overall_score === null || savedJob.overall_score < Number(filters.minScore)) return false
      }
      if (filters.statuses.length > 0) {
        if (!filters.statuses.includes(app.status)) return false
      }
      return true
    })
  }, [allApplications, filters, savedJobMap])

  const statCards = [
    {
      name: 'Saved Jobs',
      value: stats.savedJobs,
      icon: LayoutDashboard,
      accent: 'blue',
      href: '/jobs',
    },
    {
      name: 'Applications',
      value: stats.applications,
      icon: FileText,
      accent: 'green',
      href: '/applications',
    },
    {
      name: 'Documents',
      value: stats.documents,
      icon: ClipboardCheck,
      accent: 'purple',
      href: '/documents',
    },
    {
      name: 'Avg Match Score',
      value: `${stats.avgMatchScore}%`,
      icon: TrendingUp,
      accent: 'yellow',
      href: '/jobs',
    },
    {
      name: 'Submitted',
      value: stats.applicationsByStatus.submitted || 0,
      icon: Send,
      accent: 'green',
      href: '/applications?status=submitted',
    },
    {
      name: 'Interviews',
      value: stats.applicationsByStatus.interview || 0,
      icon: Briefcase,
      accent: 'purple',
      href: '/applications?status=interview',
    },
    {
      name: 'Offers',
      value: stats.applicationsByStatus.offer || 0,
      icon: Award,
      accent: 'yellow',
      href: '/applications?status=offer',
    },
  ]

  if (loading) {
    return (
      <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
        <div className="flex items-center justify-center h-64">
          <div className="loading-spinner" />
        </div>
      </div>
    )
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Dashboard</h1>
            <p className="page-description">Overview of your job search pipeline</p>
          </div>
          <Link to="/jobs">
            <Button variant="primary" size="lg"><Sparkles className="mr-2 h-4 w-4" />Discover Jobs</Button>
          </Link>
        </div>

        {/* Stats Grid */}
        <div className="stats-grid">
          {statCards.map((stat) => (
            <Link key={stat.name} to={stat.href} className="block">
              <div className={`stat-card glass-${stat.accent}`}>
                <div className={`stat-icon icon-bg-${stat.accent}`}>
                  <stat.icon className="h-5 w-5" />
                </div>
                <div className="stat-content">
                  <p className="stat-label">{stat.name}</p>
                  <p className="stat-value">{stat.value}</p>
                </div>
              </div>
            </Link>
          ))}
        </div>

        {/* Tab Navigation */}
        <div className="tabs-list" role="tablist">
          <button
            onClick={() => setActiveTab('kanban')}
            className={`tabs-trigger ${activeTab === 'kanban' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'kanban'}
          >
            <Kanban className="h-4 w-4 inline mr-1" /> Kanban Board
          </button>
          <button
            onClick={() => setActiveTab('pipeline')}
            className={`tabs-trigger ${activeTab === 'pipeline' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'pipeline'}
          >
            <BarChart2 className="h-4 w-4 inline mr-1" /> Pipeline
          </button>
          <button
            onClick={() => setActiveTab('activity')}
            className={`tabs-trigger ${activeTab === 'activity' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'activity'}
          >
            <Clock className="h-4 w-4 inline mr-1" /> Activity
          </button>
        </div>

        {/* Tab Content */}
        {activeTab === 'kanban' && (
          <div className="space-y-6">
            <ApplicationKanban />
          </div>
        )}

        {activeTab === 'pipeline' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>Pipeline Funnel</h2>
              <SavedViews
                currentFilters={filters}
                onFiltersChange={setFilters}
              />
            </div>
            <PipelineFunnel applications={filteredApplications} />
          </div>
        )}

        {activeTab === 'activity' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>Recent Activity</h2>
              <SavedViews
                currentFilters={filters}
                onFiltersChange={setFilters}
              />
            </div>
            <ActivityFeed
              applications={filteredApplications}
              savedJobs={allSavedJobs}
              documents={allDocuments}
              limit={30}
            />
          </div>
        )}

        {/* Quick Links Section (always visible at bottom) */}
        <div className="content-grid">
          <Card variant="glass-panel">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Recent Saved Jobs</CardTitle>
                  <CardDescription>Your latest tracked positions</CardDescription>
                </div>
                <Link to="/jobs" className="text-sm underline" style={{ color: 'var(--accent-blue)' }}>
                  View all <ArrowRight className="h-4 w-4 inline" />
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
                  <p className="empty-state-description">Discover profile-matched jobs to start tracking</p>
                  <Link to="/jobs">
                    <Button variant="primary" size="sm">
                      <Sparkles className="h-4 w-4 mr-1" /> Discover Jobs
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {recentJobs.map((job) => (
                    <Link key={job.id} to={`/jobs/${job.id}`} className="block">
                      <div className="glass-subtle p-3 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 min-w-0">
                            <h4 className="font-medium truncate" style={{ color: 'var(--text-primary)' }}>{job.job?.title || 'Unknown'}</h4>
                            <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>{job.job?.company || 'Unknown'}</p>
                            <div className="flex items-center gap-2 mt-1">
                              {job.overall_score !== null && (
                                <span className="text-sm font-medium" style={{ color: getScoreColor(job.overall_score) }}>
                                  {job.overall_score}%
                                </span>
                              )}
                              {job.verdict && (
                                <span className="text-xs px-2 py-0.5 rounded-full" style={{
                                  background: getVerdictColor(job.verdict).bg,
                                  color: getVerdictColor(job.verdict).text
                                }}>
                                  {job.verdict.replace('_', ' ')}
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card variant="glass-panel">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Recent Applications</CardTitle>
                  <CardDescription>Your latest job applications</CardDescription>
                </div>
                <Link to="/applications" className="text-sm underline" style={{ color: 'var(--accent-blue)' }}>
                  View all <ArrowRight className="h-4 w-4 inline" />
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
                  <p className="empty-state-description">Create your first application to start tracking</p>
                  <Link to="/applications">
                    <Button variant="primary" size="sm">
                      <Plus className="h-4 w-4 mr-1" /> Create your first application
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {recentApps.map((app) => (
                    <Link key={app.id} to={`/applications/${app.id}`} className="block">
                      <div className="glass-subtle p-3 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <div className="flex items-center justify-between gap-4">
                          <div className="flex-1 min-w-0">
                            <h4 className="font-medium truncate" style={{ color: 'var(--text-primary)' }}>{app.job?.title || 'Unknown'}</h4>
                            <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>{app.job?.company || 'Unknown'}</p>
                          </div>
                          <span className="text-xs px-2 py-1 rounded-full" style={{
                            background: getStatusColor(app.status).bg,
                            color: getStatusColor(app.status).text
                          }}>
                            {app.status.replace('_', ' ')}
                          </span>
                        </div>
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
