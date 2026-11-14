import { useEffect, useState } from 'react'
import { api, pollTaskStatus } from '../lib/api'
import { Card, CardContent } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/Select'
import { Badge } from '../components/ui/Badge'
import { FileText, Briefcase, Plus, Trash2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'react-hot-toast'
import type { Application, ApplicationStatus } from '../types'
import { ApplicationReviewModal } from '../components/ApplicationReviewModal'

const statusOptions: { value: ApplicationStatus; label: string }[] = [
  { value: 'draft', label: 'Draft' },
  { value: 'ready_to_send', label: 'Ready to Send' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'interview', label: 'Interview' },
  { value: 'offer', label: 'Offer' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
]

const getStatusBadge = (status: ApplicationStatus) => {
  const variants: Record<ApplicationStatus, string> = {
    draft: 'badge-slate',
    ready_to_send: 'badge-blue',
    submitted: 'badge-green',
    interview: 'badge-purple',
    offer: 'badge-yellow',
    rejected: 'badge-red',
    withdrawn: 'badge-slate',
  }
  return variants[status]
}

export function ApplicationsPage() {
  const navigate = useNavigate()
  const [applications, setApplications] = useState<Application[]>([])
  const [loading, setLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | 'all'>('all')
  const [view, setView] = useState<'all' | 'applied'>('all')
  const [generating, setGenerating] = useState<string | null>(null)
  const [reviewModalOpen, setReviewModalOpen] = useState(false)
  const [applicationToSubmit, setApplicationToSubmit] = useState<Application | null>(null)

  useEffect(() => {
    fetchApplications()
  }, [statusFilter, view])

  const fetchApplications = async () => {
    setLoading(true)
    try {
      const effectiveStatus = view === 'applied' ? 'submitted' : statusFilter
      const params = effectiveStatus !== 'all' ? { status: effectiveStatus } : {}
      const res = await api.get('/jobs/applications', { params })
      setApplications(res.data)
    } catch {
      toast.error('Failed to load applications')
    } finally {
      setLoading(false)
    }
  }

  const handleStatusChange = async (applicationId: string, newStatus: ApplicationStatus) => {
    const app = applications.find(a => a.id === applicationId)
    if (!app) return

    // If changing to 'submitted', open review modal instead of direct submit
    if (newStatus === 'submitted' && app.status !== 'submitted') {
      setApplicationToSubmit(app)
      setReviewModalOpen(true)
      return
    }

    try {
      await api.patch(`/jobs/applications/${applicationId}`, { status: newStatus })
      setApplications(apps => apps.map(a => a.id === applicationId ? { ...a, status: newStatus } : a))
      toast.success('Status updated')
    } catch {
      toast.error('Failed to update status')
      fetchApplications()
    }
  }

  const handleConfirmSubmit = async () => {
    if (!applicationToSubmit) return
    setReviewModalOpen(false)
    setApplicationToSubmit(null)
    await fetchApplications()
  }

  const handleTaskCompletion = async (
    jobId: string,
    onSuccess: () => void,
    onError?: (msg: string) => void
  ) => {
    try {
      const result = await pollTaskStatus(
        jobId,
        (status) => {
          if (status === 'started') {
            toast.loading('Generating documents...', { id: jobId })
          }
        }
      )
      toast.dismiss(jobId)
      if (result.status === 'finished') {
        onSuccess()
      } else if (onError) {
        onError(result.error || 'Task failed')
      }
    } catch (error: unknown) {
      toast.dismiss(jobId)
      const message = error instanceof Error ? error.message : 'Task failed'
      if (onError) onError(message)
    }
  }

  const handleGenerateDocs = async (applicationId: string) => {
    setGenerating(`docs-${applicationId}`)
    try {
      const response = await api.post(`/documents/application/${applicationId}`)
      if (response.data.status === 'queued') {
        toast.loading('Generating application documents...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Documents generated', { id: response.data.job_id })
            navigate('/documents')
            setGenerating(null)
          },
          (msg) => {
            toast.error(msg, { id: response.data.job_id })
            setGenerating(null)
          }
        )
      }
    } catch {
      toast.error('Failed to generate documents')
      setGenerating(null)
    }
  }

  const handleGetInterviewPrep = async (applicationId: string) => {
    setGenerating(`prep-${applicationId}`)
    try {
      const response = await api.post(`/documents/interview-prep/${applicationId}`)
      if (response.data.status === 'queued') {
        toast.loading('Generating interview prep...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Interview prep generated', { id: response.data.job_id })
            navigate('/documents')
            setGenerating(null)
          },
          (msg) => {
            toast.error(msg, { id: response.data.job_id })
            setGenerating(null)
          }
        )
      }
    } catch {
      toast.error('Failed to generate interview prep')
      setGenerating(null)
    }
  }

  const handleDelete = async (applicationId: string) => {
    if (!confirm('Delete this application?')) return
    try {
      await api.delete(`/jobs/applications/${applicationId}`)
      toast.success('Application deleted')
      setApplications(apps => apps.filter(a => a.id !== applicationId))
    } catch {
      toast.error('Failed to delete application')
    }
  }

  return (
    <>
      <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="page-title">Applications</h1>
              <p className="page-description">Track your job applications</p>
            </div>
          </div>

          <div className="flex gap-2" role="tablist" aria-label="Application views">
            <button type="button" role="tab" aria-selected={view === 'all'} onClick={() => setView('all')}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${view === 'all' ? 'bg-primary-600 text-white' : 'glass-subtle'}`}>
              All Applications
            </button>
            <button type="button" role="tab" aria-selected={view === 'applied'} onClick={() => setView('applied')}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${view === 'applied' ? 'bg-primary-600 text-white' : 'glass-subtle'}`}>
              Applied Jobs
            </button>
          </div>

          {/* Filter */}
          <Card variant="glass-panel">
            <CardContent className="p-4">
              <div className="flex flex-wrap items-center gap-4">
                {view === 'all' && <div className="min-w-[200px]">
                  <label className="label-base">Status</label>
                  <Select
                    value={statusFilter}
                    onValueChange={(value) => setStatusFilter(value as ApplicationStatus | 'all')}
                  >
                    <option value="all">All Statuses</option>
                    {statusOptions.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </Select>
                </div>}
                <Link to="/jobs">
                  <Button variant="primary">
                    <Plus className="h-4 w-4 mr-1" /> Apply to Job
                  </Button>
                </Link>
              </div>
            </CardContent>
          </Card>

          {/* Applications List */}
          <Card variant="glass-panel">
            <CardContent className="p-0">
              {loading ? (
                <div className="flex items-center justify-center h-64">
                  <div className="loading-spinner" />
                </div>
              ) : applications.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-state-icon icon-bg-slate">
                    <FileText className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                  </div>
                  <h3 className="empty-state-title">{view === 'applied' ? 'No successfully submitted applications yet' : 'No applications yet'}</h3>
                  <p className="empty-state-description">{view === 'applied' ? 'Confirmed submissions will appear here.' : 'Start by saving a job and creating an application'}</p>
                  <Link to="/jobs">
                    <Button variant="primary">
                      <Plus className="h-4 w-4 mr-1" /> Browse Jobs
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="divide-y" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                  {applications.map((app) => (
                    <div key={app.id} className="p-4 glass-subtle transition-all hover:glass-panel" style={{ borderTop: 'none' }}>
                      <div className="flex items-start justify-between gap-4">
                        <Link to={`/applications/${app.id}`} className="flex-1 min-w-0">
                          <div className="flex items-start justify-between gap-4">
                            <div>
                              <h4 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                                {app.job?.title || 'Unknown'}
                              </h4>
                              <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                                {app.job?.company || 'Unknown'} • {app.job?.location || 'Remote'}
                              </p>
                            </div>
                            <Badge variant={getStatusBadge(app.status) as any} className="text-xs">
                              {app.status.replace('_', ' ')}
                            </Badge>
                          </div>
                          {app.cover_letter_text && (
                            <p className="mt-2 text-sm line-clamp-2 break-words" style={{ color: 'var(--text-secondary)' }}>
                              {app.cover_letter_text}
                            </p>
                          )}
                        </Link>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          <Select
                            value={app.status}
                            onValueChange={(value) => handleStatusChange(app.id, value as ApplicationStatus)}
                            className="w-36"
                          >
                            {statusOptions.map(opt => (
                              <option key={opt.value} value={opt.value}>{opt.label}</option>
                            ))}
                          </Select>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleGenerateDocs(app.id)}
                            disabled={generating?.startsWith(`docs-${app.id}`)}
                            loading={generating?.startsWith(`docs-${app.id}`)}
                          >
                            <FileText className="h-4 w-4 mr-1" /> Docs
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleGetInterviewPrep(app.id)}
                            disabled={generating?.startsWith(`prep-${app.id}`)}
                            loading={generating?.startsWith(`prep-${app.id}`)}
                          >
                            <Briefcase className="h-4 w-4" />
                          </Button>
                          <Button variant="ghost" size="sm" className="text-red-600" onClick={() => handleDelete(app.id)}>
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Application Review Modal */}
      {applicationToSubmit && <ApplicationReviewModal
        application={applicationToSubmit}
        isOpen={reviewModalOpen}
        onClose={() => {
          setReviewModalOpen(false)
          setApplicationToSubmit(null)
          fetchApplications()
        }}
        onSubmit={handleConfirmSubmit}
      />}
    </>
  )
}
