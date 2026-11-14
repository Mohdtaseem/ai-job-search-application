import { useCallback, useEffect, useState } from 'react'
import { Filter, ArrowUpDown, RefreshCw, Plus, ChevronDown, ChevronRight } from 'lucide-react'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import { Card, CardContent } from '../ui/Card'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { KanbanColumn } from './KanbanColumn'
import { api, pollTaskStatus } from '../../lib/api'
import { toast } from 'react-hot-toast'
import type { Application, SavedJob } from '../../types'

const KANBAN_STATUSES: Application['status'][] = [
  'draft',
  'ready_to_send',
  'submitted',
  'interview',
  'offer',
  'rejected',
  'withdrawn',
]

const statusLabels: Record<Application['status'], string> = {
  draft: 'Draft',
  ready_to_send: 'Ready to Send',
  submitted: 'Submitted',
  interview: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
}

interface KanbanFilters {
  search: string
  dateFrom: string
  dateTo: string
  minScore: string
  company: string
  statuses: string[]
}

export function ApplicationKanban() {
  const [applications, setApplications] = useState<Application[]>([])
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([])
  const [loading, setLoading] = useState(true)
  const [draggedAppId, setDraggedAppId] = useState<string | null>(null)
  const [dragOverStatus, setDragOverStatus] = useState<Application['status'] | null>(null)
  const [filters, setFilters] = useState<KanbanFilters>({
    search: '',
    dateFrom: '',
    dateTo: '',
    minScore: '',
    company: '',
    statuses: [],
  })
  const [showFilters, setShowFilters] = useState(false)
  const [creatingApp, setCreatingApp] = useState(false)
  // Compact expandable columns - track which columns are expanded
  const [expandedColumns, setExpandedColumns] = useState<Set<Application['status']>>(new Set(KANBAN_STATUSES))

  const toggleColumn = useCallback((status: Application['status']) => {
    setExpandedColumns((prev) => {
      const next = new Set(prev)
      if (next.has(status)) {
        next.delete(status)
      } else {
        next.add(status)
      }
      return next
    })
  }, [])

  const expandAll = useCallback(() => {
    setExpandedColumns(new Set(KANBAN_STATUSES))
  }, [])

  const collapseAll = useCallback(() => {
    setExpandedColumns(new Set())
  }, [])

  // Fetch data on mount
  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    setLoading(true)
    try {
      const [appsRes, jobsRes] = await Promise.all([
        api.get('/jobs/applications?limit=100'), // Backend max is 100
        api.get('/jobs/saved?limit=100'),       // Backend max is 100
      ])
      setApplications(appsRes.data)
      setSavedJobs(jobsRes.data)
    } catch (error) {
      console.error('Failed to fetch kanban data:', error)
      toast.error('Failed to load applications')
    } finally {
      setLoading(false)
    }
  }

  // Filter applications
  const filteredApplications = applications.filter((app) => {
    // Search filter
    if (filters.search) {
      const searchLower = filters.search.toLowerCase()
      const title = app.job?.title?.toLowerCase() || ''
      const company = app.job?.company?.toLowerCase() || ''
      if (!title.includes(searchLower) && !company.includes(searchLower)) {
        return false
      }
    }

    // Company filter
    if (filters.company && app.job?.company) {
      if (!app.job.company.toLowerCase().includes(filters.company.toLowerCase())) {
        return false
      }
    }

    // Date range filter
    if (filters.dateFrom && app.created_at) {
      if (new Date(app.created_at) < new Date(filters.dateFrom)) return false
    }
    if (filters.dateTo && app.created_at) {
      if (new Date(app.created_at) > new Date(filters.dateTo)) return false
    }

    // Min score filter - check savedJobs for score
    if (filters.minScore && app.job?.id) {
      const savedJob = savedJobs.find(sj => sj.job_id === app.job_id)
      if (!savedJob || savedJob.overall_score === null || savedJob.overall_score < Number(filters.minScore)) {
        return false
      }
    }

    // Status filter
    if (filters.statuses.length > 0) {
      if (!filters.statuses.includes(app.status)) return false
    }

    return true
  })

  // Group by status
  const applicationsByStatus = KANBAN_STATUSES.reduce(
    (acc, status) => {
      acc[status] = filteredApplications.filter((app) => app.status === status)
      return acc
    },
    {} as Record<Application['status'], Application[]>
  )

  // Create a map of job_id to savedJob for quick lookup
  const savedJobMap = new Map(savedJobs.map(sj => [sj.job_id, sj]))

  // Drag and drop handlers
  const handleDragStart = useCallback((e: React.DragEvent, appId: string) => {
    setDraggedAppId(appId)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('applicationId', appId)
  }, [])

  const handleDragEnd = useCallback(() => {
    setDraggedAppId(null)
    setDragOverStatus(null)
  }, [])

  const handleDragOver = useCallback((e: React.DragEvent, status: Application['status']) => {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    setDragOverStatus(status)
  }, [])

  const handleDragLeave = useCallback(() => {
    setDragOverStatus(null)
  }, [])

  const handleDrop = useCallback(async (e: React.DragEvent, newStatus: Application['status']) => {
    e.preventDefault()
    const appId = e.dataTransfer.getData('applicationId') || draggedAppId

    if (!appId || appId === draggedAppId) {
      setDraggedAppId(null)
      setDragOverStatus(null)
      return
    }

    const app = applications.find((a) => a.id === appId)
    if (!app || app.status === newStatus) {
      setDraggedAppId(null)
      setDragOverStatus(null)
      return
    }

    // Optimistic update
    setApplications((prev) =>
      prev.map((a) => (a.id === appId ? { ...a, status: newStatus } : a))
    )

    try {
      await api.patch(`/jobs/applications/${appId}`, { status: newStatus })
      toast.success(`Moved to ${statusLabels[newStatus]}`)
    } catch (error) {
      // Revert on error
      setApplications((prev) =>
        prev.map((a) => (a.id === appId ? { ...a, status: app.status } : a))
      )
      toast.error('Failed to update status')
    } finally {
      setDraggedAppId(null)
      setDragOverStatus(null)
    }
  }, [applications, draggedAppId])

  // Generate documents for application
  const handleGenerateDocs = async (applicationId: string) => {
    try {
      const response = await api.post('/documents/application', { application_id: applicationId })
      if (response.data.status === 'queued') {
        toast.loading('Generating documents...', { id: response.data.job_id })
        const result = await pollTaskStatus(response.data.job_id)
        toast.dismiss(response.data.job_id)
        if (result.status === 'finished') {
          toast.success('Documents generated successfully')
        } else {
          toast.error(result.error || 'Document generation failed')
        }
      }
    } catch (error) {
      toast.error('Failed to generate documents')
    }
  }

  // Submit application
  const handleSubmit = async (applicationId: string) => {
    try {
      const response = await api.post(`/jobs/applications/${applicationId}/submit`)
      if (response.data.status === 'queued') {
        toast.loading('Submitting application...', { id: response.data.job_id })
        const result = await pollTaskStatus(response.data.job_id)
        toast.dismiss(response.data.job_id)
        if (result.status === 'finished') {
          toast.success('Application submitted successfully')
          fetchData() // Refresh to get updated status
        } else {
          toast.error(result.error || 'Submission failed')
        }
      } else if (response.data.status === 'manual_action_required') {
        toast.success('Manual action required - check application details')
        fetchData()
      } else {
        toast.success('Application submitted')
        fetchData()
      }
    } catch (error: any) {
      const msg = error?.response?.data?.detail || 'Failed to submit application'
      toast.error(msg)
    }
  }

  // Create new application from saved job
  const handleCreateApplication = async (savedJobId: string) => {
    const savedJob = savedJobs.find((j) => j.id === savedJobId)
    if (!savedJob || !savedJob.job_id) return

    setCreatingApp(true)
    try {
      await api.post('/jobs/applications', { job_id: savedJob.job_id })
      toast.success('Application created')
      fetchData()
    } catch (error: any) {
      const msg = error?.response?.data?.detail || 'Failed to create application'
      toast.error(msg)
    } finally {
      setCreatingApp(false)
    }
  }

  // View details - navigate to application detail page
  const handleViewDetails = (applicationId: string) => {
    window.location.href = `/applications/${applicationId}`
  }

  // Get unique companies for filter dropdown
  const uniqueCompanies = [...new Set(
    applications.map((a) => a.job?.company).filter((c): c is string => Boolean(c))
  )].sort()

  if (loading) {
    return (
      <div className="flex items-center justify-center h-80">
        <div className="loading-spinner" />
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header with filters */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Application Tracker</h1>
          <p className="page-description">Drag and drop applications between stages</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button variant="outline" size="sm" onClick={() => setShowFilters(!showFilters)}>
            <Filter className="h-4 w-4 mr-1" />
            Filters
          </Button>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm">
                <ArrowUpDown className="h-4 w-4 mr-1" />
                Sort
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem>Date: Newest First</DropdownMenuItem>
              <DropdownMenuItem>Date: Oldest First</DropdownMenuItem>
              <DropdownMenuItem>Match Score: High to Low</DropdownMenuItem>
              <DropdownMenuItem>Match Score: Low to High</DropdownMenuItem>
              <DropdownMenuItem>Company A-Z</DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem>Status Order (Default)</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>

          <Button variant="outline" size="sm" onClick={fetchData}>
            <RefreshCw className="h-4 w-4 mr-1" />
            Refresh
          </Button>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm">
                <ChevronDown className="h-4 w-4 mr-1" />
                Columns
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={expandAll}>
                <ChevronDown className="h-4 w-4 mr-2" /> Expand All
              </DropdownMenuItem>
              <DropdownMenuItem onClick={collapseAll}>
                <ChevronRight className="h-4 w-4 mr-2" /> Collapse All
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {/* Filter Panel */}
      {showFilters && (
        <Card variant="glass-panel" className="border-white/50 animate-slide-down">
          <CardContent className="p-4">
            <div className="flex flex-wrap items-end gap-4">
              <div className="flex-1 min-w-[200px]">
                <label className="label-base">Search</label>
                <Input
                  placeholder="Search by title or company..."
                  value={filters.search}
                  onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                />
              </div>
              <div className="min-w-[150px]">
                <label className="label-base">Company</label>
                <Select
                  value={filters.company || ''}
                  onValueChange={(value) => setFilters({ ...filters, company: value })}
                >
                  <option value="">All Companies</option>
                  {uniqueCompanies.map((company) => (
                    <option key={company} value={company}>{company}</option>
                  ))}
                </Select>
              </div>
              <div className="min-w-[120px]">
                <label className="label-base">Min Score</label>
                <Select
                  value={filters.minScore || ''}
                  onValueChange={(value) => setFilters({ ...filters, minScore: value })}
                >
                  <option value="">Any</option>
                  <option value="50">50%+</option>
                  <option value="60">60%+</option>
                  <option value="70">70%+</option>
                  <option value="80">80%+</option>
                  <option value="90">90%+</option>
                </Select>
              </div>
              <div className="min-w-[150px]">
                <label className="label-base">Status</label>
                <Select
                  value={filters.statuses.join(',') || ''}
                  onValueChange={(value) => setFilters({ ...filters, statuses: value ? value.split(',') : [] })}
                >
                  <option value="">All Statuses</option>
                  {KANBAN_STATUSES.map((status) => (
                    <option key={status} value={status}>{statusLabels[status]}</option>
                  ))}
                </Select>
              </div>
              <div className="min-w-[150px]">
                <label className="label-base">Date From</label>
                <Input
                  type="date"
                  value={filters.dateFrom}
                  onChange={(e) => setFilters({ ...filters, dateFrom: e.target.value })}
                />
              </div>
              <div className="min-w-[150px]">
                <label className="label-base">Date To</label>
                <Input
                  type="date"
                  value={filters.dateTo}
                  onChange={(e) => setFilters({ ...filters, dateTo: e.target.value })}
                />
              </div>
              {Object.values(filters).some((v) => Array.isArray(v) ? v.length > 0 : v !== '') && (
                <Button variant="ghost" size="sm" onClick={() => setFilters({ search: '', dateFrom: '', dateTo: '', minScore: '', company: '', statuses: [] })}>
                  Clear Filters
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Kanban Board - FIXED: Using new kanban-board layout with proper column sizing */}
      <div className="kanban-board">
        {KANBAN_STATUSES.map((status) => (
          <KanbanColumn
            key={status}
            status={status}
            title={statusLabels[status]}
            applications={applicationsByStatus[status]}
            savedJobMap={savedJobMap}
            onDragStart={handleDragStart}
            onDragEnd={handleDragEnd}
            onDragOver={handleDragOver}
            onDrop={handleDrop}
            onDragLeave={handleDragLeave}
            onGenerateDocs={handleGenerateDocs}
            onSubmit={handleSubmit}
            onViewDetails={handleViewDetails}
            onStatusChange={async () => {}} // Not used directly, handled by drop
            isDraggingOver={dragOverStatus === status}
            isExpanded={expandedColumns.has(status)}
            onToggle={() => toggleColumn(status)}
          />
        ))}

        {/* Add Application Column */}
        <div className="kanban-column flex-shrink-0">
          <Card variant="glass-panel" className="border-2 border-dashed border-white/50 h-full">
            <CardContent className="p-4 h-full flex flex-col">
              <div className="text-center py-8 flex-1 flex flex-col justify-center">
                <div className="mx-auto mb-3 w-12 h-12 rounded-full icon-bg-blue flex items-center justify-center">
                  <Plus className="h-6 w-6" style={{ color: 'var(--accent-blue)' }} />
                </div>
                <h3 className="font-medium" style={{ color: 'var(--text-primary)' }}>Add Application</h3>
                <p className="text-sm mt-1 mb-4" style={{ color: 'var(--text-tertiary)' }}>Create from saved jobs</p>

                {savedJobs.length === 0 ? (
                  <p className="text-sm" style={{ color: 'var(--text-muted)' }}>No saved jobs available</p>
                ) : (
                  <div className="space-y-2 max-h-60 overflow-y-auto w-full">
                    {savedJobs
                      .filter((sj) => sj.job_id && !applications.some((a) => a.job_id === sj.job_id))
                      .slice(0, 10)
                      .map((sj) => (
                        <Button
                          key={sj.id}
                          variant="outline"
                          size="sm"
                          className="w-full justify-start gap-2 text-left"
                          onClick={() => handleCreateApplication(sj.id)}
                          disabled={creatingApp}
                        >
                          <span className="truncate font-medium" style={{ color: 'var(--text-primary)' }}>{sj.job?.title || 'Unknown'}</span>
                          <span className="text-xs truncate" style={{ color: 'var(--text-tertiary)' }}>{sj.job?.company || 'Unknown'}</span>
                        </Button>
                      ))}
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-4 text-sm" style={{ color: 'var(--text-tertiary)' }}>
        <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>Legend:</span>
        {KANBAN_STATUSES.map((status) => (
          <span key={status} className="flex items-center gap-1.5">
            <span className={`w-3 h-3 rounded-full ${getStatusColorClass(status)}`} />
            <span>{statusLabels[status]}</span>
          </span>
        ))}
      </div>
    </div>
  )
}

function getStatusColorClass(status: Application['status']): string {
  const classes: Record<Application['status'], string> = {
    draft: 'bg-[var(--accent-slate)]',
    ready_to_send: 'bg-[var(--accent-blue)]',
    submitted: 'bg-[var(--accent-green)]',
    interview: 'bg-[var(--accent-purple)]',
    offer: 'bg-[var(--accent-yellow)]',
    rejected: 'bg-[var(--accent-red)]',
    withdrawn: 'bg-[var(--accent-slate)]',
  }
  return classes[status]
}