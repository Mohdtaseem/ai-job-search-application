import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Briefcase, CalendarDays, CheckCircle2, Clock3, Download, ExternalLink, FileText, MapPin, MessageSquare, RefreshCw, Sparkles, Building2, Users, Bell, FileCheck, History, Zap, AlertCircle, Send } from 'lucide-react'
import { toast } from 'react-hot-toast'
import { api, pollTaskStatus, autoApplyApi } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../components/ui/Tabs'
import type { Application, ApplicationStatus, GeneratedDocument, AutoApplyStatus, AutoApplyLog } from '../types'
import { CompanyResearchPanel } from '../components/applications/CompanyResearchPanel'
import { ContactsPanel } from '../components/applications/ContactsPanel'
import { RemindersPanel } from '../components/applications/RemindersPanel'
import { ChecklistPanel } from '../components/applications/ChecklistPanel'
import { HistoryPanel } from '../components/applications/HistoryPanel'

const statusLabels: Record<ApplicationStatus, string> = {
  draft: 'Draft',
  ready_to_send: 'Ready to Send',
  submitted: 'Submitted',
  interview: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
}

const statusVariants: Record<ApplicationStatus, 'slate' | 'blue' | 'green' | 'purple' | 'yellow' | 'red'> = {
  draft: 'slate',
  ready_to_send: 'blue',
  submitted: 'green',
  interview: 'purple',
  offer: 'yellow',
  rejected: 'red',
  withdrawn: 'slate',
}

const timelineStatuses: ApplicationStatus[] = ['draft', 'ready_to_send', 'submitted', 'interview']
const terminalStatuses: ApplicationStatus[] = ['offer', 'rejected', 'withdrawn']
const statusOrder: ApplicationStatus[] = [...timelineStatuses, ...terminalStatuses]

// Auto-apply status labels and colors
const autoApplyStatusLabels: Record<AutoApplyStatus, string> = {
  pending: 'Pending',
  eligibility_check: 'Eligibility Check',
  eligible: 'Eligible',
  documents_generating: 'Generating Documents',
  documents_ready: 'Documents Ready',
  prepared: 'Prepared',
  awaiting_user_review: 'Awaiting Review',
  ready_to_submit: 'Ready to Submit',
  submitting: 'Submitting',
  submitted: 'Submitted',
  manual_action_required: 'Manual Action Required',
  failed: 'Failed',
  skipped: 'Skipped',
}

const autoApplyStatusVariants: Record<AutoApplyStatus, string> = {
  pending: 'badge-slate',
  eligibility_check: 'badge-blue',
  eligible: 'badge-green',
  documents_generating: 'badge-yellow',
  documents_ready: 'badge-green',
  prepared: 'badge-purple',
  awaiting_user_review: 'badge-yellow',
  ready_to_submit: 'badge-blue',
  submitting: 'badge-purple',
  submitted: 'badge-green',
  manual_action_required: 'badge-red',
  failed: 'badge-red',
  skipped: 'badge-slate',
}

// Pipeline order for visual progress
const autoApplyPipelineOrder: AutoApplyStatus[] = [
  'pending',
  'eligibility_check',
  'eligible',
  'documents_generating',
  'documents_ready',
  'prepared',
  'awaiting_user_review',
  'ready_to_submit',
  'submitting',
  'submitted',
]

// Terminal statuses for auto-apply
const autoApplyTerminalStatuses: AutoApplyStatus[] = ['submitted', 'manual_action_required', 'failed', 'skipped']

function formatDate(value?: string | null) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function documentLabel(type: string) {
  const labels: Record<string, string> = {
    cv: 'Tailored CV',
    cover_letter: 'Cover Letter',
    interview_prep: 'Interview Preparation',
  }
  return labels[type] || type.replace(/_/g, ' ').replace(/\b\w/g, (char: string) => char.toUpperCase())
}

export function ApplicationDetailPage() {
  const { applicationId } = useParams<{ applicationId: string }>()
  const navigate = useNavigate()
  const [application, setApplication] = useState<Application | null>(null)
  const [documents, setDocuments] = useState<GeneratedDocument[]>([])
  const [autoApplyLog, setAutoApplyLog] = useState<AutoApplyLog | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [notes, setNotes] = useState('')
  const [savingNotes, setSavingNotes] = useState(false)
  const [action, setAction] = useState<'documents' | 'prep' | null>(null)
  const [activeTab, setActiveTab] = useState<'overview' | 'research' | 'contacts' | 'reminders' | 'checklist' | 'history' | 'auto_apply'>('overview')

  const loadPage = useCallback(async () => {
    if (!applicationId) {
      setLoading(false)
      setLoadError('Application ID is missing from the URL.')
      return
    }
    setLoading(true)
    setLoadError('')
    try {
      const [appResponse, docsResponse, autoApplyResponse] = await Promise.all([
        api.get<Application>(`/jobs/applications/${applicationId}`),
        api.get<GeneratedDocument[]>('/documents', { params: { limit: 100 } }),
        autoApplyApi.getLogForApplication(applicationId).catch(() => ({ data: null })),
      ])
      const currentApplication = appResponse.data
      setApplication(currentApplication)
      setNotes(currentApplication.notes || '')
      setDocuments(docsResponse.data.filter((doc) => doc.application_id === applicationId))
      setAutoApplyLog(autoApplyResponse.data)
    } catch (error: any) {
      const message = error?.response?.status === 404
        ? 'This application could not be found, or you do not have access to it.'
        : 'Could not load application details. Please try again.'
      setLoadError(message)
    } finally {
      setLoading(false)
    }
  }, [applicationId])

  useEffect(() => { void loadPage() }, [loadPage])

  const currentStatus = application?.status
  const visibleTimeline = useMemo(() => {
    if (!currentStatus) return []
    const terminal = terminalStatuses.includes(currentStatus)
    const statuses = terminal ? [...timelineStatuses, currentStatus] : timelineStatuses
    const currentIndex = statusOrder.indexOf(currentStatus)
    return statuses.map((status) => {
      const reached = statusOrder.indexOf(status) <= currentIndex
      let timestamp: string | null = null
      if (status === 'draft') timestamp = application?.created_at || application?.applied_at || null
      if (status === 'ready_to_send' && currentStatus === 'ready_to_send') timestamp = application?.updated_at || null
      if (status === 'submitted') timestamp = application?.submitted_at || (currentStatus === 'submitted' ? application?.updated_at || null : null)
      if (status === 'interview') timestamp = application?.interview_date || (currentStatus === 'interview' ? application?.updated_at || null : null)
      if (terminal && status === currentStatus) timestamp = application?.updated_at || null
      return { status, reached, timestamp }
    })
  }, [application, currentStatus])

  const saveNotes = async () => {
    if (!applicationId || !application) return
    setSavingNotes(true)
    try {
      const response = await api.patch<Application>(`/jobs/applications/${applicationId}`, { notes })
      setApplication(response.data)
      setNotes(response.data.notes || '')
      toast.success('Notes saved')
    } catch {
      toast.error('Could not save notes')
    } finally {
      setSavingNotes(false)
    }
  }

  const waitForTask = async (jobId: string, message: string) => {
    toast.loading(message, { id: jobId })
    try {
      const result = await pollTaskStatus(jobId)
      toast.dismiss(jobId)
      if (result.status === 'finished') {
        toast.success('Completed successfully')
        await loadPage()
      } else {
        toast.error(result.error || 'Task failed')
      }
    } catch (error) {
      toast.dismiss(jobId)
      toast.error(error instanceof Error ? error.message : 'Task failed')
    } finally {
      setAction(null)
    }
  }

  const generateDocuments = async () => {
    if (!applicationId) return
    setAction('documents')
    try {
      const response = await api.post(`/documents/application/${applicationId}`)
      if (response.data.status === 'queued' && response.data.job_id) {
        await waitForTask(response.data.job_id, 'Generating application documents…')
      } else {
        setAction(null)
        await loadPage()
      }
    } catch {
      setAction(null)
      toast.error('Could not start document generation')
    }
  }

  const generateInterviewPrep = async () => {
    if (!application?.job_id) return
    setAction('prep')
    try {
      const response = await api.post(`/documents/interview-prep/${application.job_id}`)
      if (response.data.status === 'queued' && response.data.job_id) {
        await waitForTask(response.data.job_id, 'Generating interview preparation…')
      } else {
        setAction(null)
      }
    } catch {
      setAction(null)
      toast.error('Could not start interview preparation')
    }
  }

  const downloadDocument = async (document: GeneratedDocument) => {
    try {
      const response = await api.get(`/documents/${document.id}/download`, { responseType: 'blob' })
      const blobUrl = URL.createObjectURL(response.data)
      const link = window.document.createElement('a')
      link.href = blobUrl
      link.download = `${documentLabel(document.document_type)}-${document.id}.pdf`
      window.document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(blobUrl)
    } catch {
      if (document.file_path) {
        toast.error('Download endpoint is unavailable. Open the Documents page to access generated files.')
      } else {
        toast.error('Could not download this document')
      }
    }
  }

  if (loading) {
    return <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}><div className="flex min-h-64 items-center justify-center" role="status" aria-label="Loading application"><div className="h-10 w-10 animate-spin rounded-full border-4 border-primary-500 border-t-transparent" /></div></div>
  }

  if (loadError || !application) {
    return (
      <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
        <div className="mx-auto max-w-3xl space-y-5">
          <Link to="/applications" className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--accent-blue)' }}><ArrowLeft className="h-4 w-4" /> Back to applications</Link>
          <Card variant="glass-panel"><CardContent className="py-12 text-center">
            <FileText className="mx-auto mb-4 h-12 w-12" style={{ color: 'var(--accent-slate)' }} />
            <h1 className="text-xl font-semibold" style={{ color: 'var(--text-primary)' }}>Application unavailable</h1>
            <p className="mt-2" style={{ color: 'var(--text-tertiary)' }}>{loadError || 'No application data was returned.'}</p>
            <div className="mt-6 flex justify-center gap-3"><Button variant="outline" onClick={() => navigate('/applications')}>Applications</Button>{applicationId && <Button onClick={() => void loadPage()}><RefreshCw className="h-4 w-4" /> Retry</Button>}</div>
          </CardContent></Card>
        </div>
      </div>
    )
  }

  const job = application.job
  const matchScore = (application as Application & { overall_score?: number | null }).overall_score
  const appliedDate = formatDate(application.applied_at)
  const manualActionNote = application.notes?.split('\n').find((note) => /manual application required/i.test(note))

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link to="/applications" className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--accent-blue)' }}><ArrowLeft className="h-4 w-4" /> Applications</Link>
          <Button variant="outline" size="sm" onClick={() => void loadPage()}><RefreshCw className="h-4 w-4" /> Refresh</Button>
        </div>

        {/* Main Application Card */}
        <Card variant="glass-panel">
          <CardContent className="p-6">
            <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-start">
              <div className="min-w-0">
                <p className="mb-2 text-sm font-medium" style={{ color: 'var(--accent-blue)' }}>Application overview</p>
                <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>{job?.title || 'Job application'}</h1>
                <p className="mt-1 text-lg" style={{ color: 'var(--text-secondary)' }}>{job?.company || 'Company not specified'}</p>
                <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                  <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{job?.location || 'Location not specified'}</span>
                  {job?.salary_range && <span>{job.salary_range}</span>}
                  {job?.portal && <span>{job.portal}</span>}
                  {appliedDate && <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-4 w-4" />Created {appliedDate}</span>}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                {matchScore != null && <div className="rounded-xl glass-blue px-4 py-2 text-center"><div className="text-2xl font-bold" style={{ color: 'var(--accent-blue)' }}>{matchScore}%</div><div className="text-xs" style={{ color: 'var(--accent-blue)' }}>Match score</div></div>}
                <Badge variant={statusVariants[application.status]} className="px-3 py-1.5 text-sm font-semibold">{statusLabels[application.status] || application.status}</Badge>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              {job?.url && <a href={job.url} target="_blank" rel="noreferrer"><Button variant="outline" size="sm"><ExternalLink className="h-4 w-4" /> View Job</Button></a>}
              <Button size="sm" onClick={() => void generateDocuments()} loading={action === 'documents'}><FileText className="h-4 w-4" /> Generate Documents</Button>
              <Button size="sm" variant="outline" onClick={() => void generateInterviewPrep()} loading={action === 'prep'}><Sparkles className="h-4 w-4" /> Interview Preparation</Button>
            </div>
          </CardContent>
        </Card>

        {/* Tabs */}
        <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="space-y-4">
          <TabsList className="grid w-full grid-cols-2 md:grid-cols-3 lg:grid-cols-7">
            <TabsTrigger value="overview">
              <FileText className="h-4 w-4 mr-2" />
              Overview
            </TabsTrigger>
            <TabsTrigger value="research">
              <Building2 className="h-4 w-4 mr-2" />
              Company Research
            </TabsTrigger>
            <TabsTrigger value="contacts">
              <Users className="h-4 w-4 mr-2" />
              Contacts
            </TabsTrigger>
            <TabsTrigger value="reminders">
              <Bell className="h-4 w-4 mr-2" />
              Follow-ups
            </TabsTrigger>
            <TabsTrigger value="checklist">
              <FileCheck className="h-4 w-4 mr-2" />
              Checklist
            </TabsTrigger>
            <TabsTrigger value="history">
              <History className="h-4 w-4 mr-2" />
              History
            </TabsTrigger>
            <TabsTrigger value="auto_apply">
              <Zap className="h-4 w-4 mr-2" />
              Auto-Apply
            </TabsTrigger>
          </TabsList>

          {/* Overview Tab */}
          <TabsContent value="overview" className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-3">
              <div className="space-y-6 lg:col-span-2">
                <Card variant="glass-panel">
                  <CardHeader><CardTitle>Application timeline</CardTitle></CardHeader>
                  <CardContent>
                    <ol className="space-y-4">
                      {visibleTimeline.map(({ status, reached, timestamp }, index) => (
                        <li key={`${status}-${index}`} className="flex gap-3">
                          <div className="flex flex-col items-center">{reached ? <CheckCircle2 className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} /> : <Clock3 className="h-5 w-5" style={{ color: 'var(--text-muted)' }} />}{index < visibleTimeline.length - 1 && <span className={`mt-1 h-6 w-px ${reached ? 'bg-primary-200' : 'bg-gray-200'}`} style={{ backgroundColor: reached ? 'var(--accent-blue)' : 'var(--glass-border-subtle)' }} />}</div>
                          <div className="pb-2"><p className={`text-sm font-medium ${reached ? '' : 'text-gray-400'}`} style={{ color: reached ? 'var(--text-primary)' : 'var(--text-muted)' }}>{statusLabels[status]}</p><p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{timestamp ? formatDate(timestamp) : reached ? 'Reached; timestamp not recorded' : 'Not reached'}</p></div>
                        </li>
                      ))}
                    </ol>
                  </CardContent>
                </Card>

                <Card variant="glass-panel">
                  <CardHeader><CardTitle>Generated documents</CardTitle></CardHeader>
                  <CardContent>
                    {documents.length === 0 ? <div className="empty-state py-5"><div className="empty-state-icon icon-bg-slate"><FileText className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} /></div><p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>No documents are linked to this application yet.</p><Button className="mt-4" size="sm" onClick={() => void generateDocuments()} loading={action === 'documents'}>Generate CV and cover letter</Button></div> : <ul className="divide-y" style={{ borderColor: 'var(--glass-border-subtle)' }}>{documents.map((document) => <li key={document.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div className="flex min-w-0 items-center gap-3"><div className="rounded-lg glass-blue p-2"><FileText className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} /></div><div className="min-w-0"><p className="font-medium" style={{ color: 'var(--text-primary)' }}>{documentLabel(document.document_type)}</p><p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Created {formatDate(document.created_at) || 'date unavailable'}</p></div></div><div className="flex gap-2"><Button size="sm" variant="outline" onClick={() => void downloadDocument(document)}><Download className="h-4 w-4" /> Download</Button><Link to="/documents"><Button size="sm" variant="ghost">Preview</Button></Link></div></li>)}</ul>}
                  </CardContent>
                </Card>

                {job?.description && <Card variant="glass-panel"><CardHeader><CardTitle>Job details</CardTitle></CardHeader><CardContent><div className="whitespace-pre-wrap text-sm leading-6" style={{ color: 'var(--text-secondary)' }}>{job.description}</div></CardContent></Card>}
              </div>

              <div className="space-y-6">
                <Card variant="glass-panel">
                  <CardHeader><CardTitle>Application notes</CardTitle></CardHeader>
                  <CardContent><label htmlFor="application-notes" className="sr-only">Application notes</label><textarea id="application-notes" value={notes} onChange={(event) => setNotes(event.target.value)} rows={7} placeholder="Add your notes, follow-ups, or reminders…" className="input-base w-full" /><div className="mt-3 flex justify-end"><Button size="sm" onClick={() => void saveNotes()} loading={savingNotes}><MessageSquare className="h-4 w-4" /> Save notes</Button></div></CardContent>
                </Card>

                <Card variant="glass-panel">
                  <CardHeader><CardTitle>Submission information</CardTitle></CardHeader>
                  <CardContent className="space-y-4 text-sm">
                    <div><p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Submission status</p><p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{statusLabels[application.status]}</p></div>
                    <div><p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>ATS / Portal</p><p className="mt-1" style={{ color: 'var(--text-secondary)' }}>{job?.portal || 'Not recorded'}</p></div>
                    <div><p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Application URL</p>{job?.url ? <a className="mt-1 inline-block break-all underline" href={job.url} target="_blank" rel="noreferrer" style={{ color: 'var(--accent-blue)' }}>{job.url}</a> : <p className="mt-1" style={{ color: 'var(--text-secondary)' }}>Not recorded</p>}</div>
                    <div className="flex items-start gap-2 rounded-lg p-3 text-xs leading-5" style={{ backgroundColor: 'rgba(59, 130, 246, 0.08)', color: 'var(--text-secondary)' }}>
                      <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" style={{ color: 'var(--accent-blue)' }} />
                      <p>{manualActionNote
                        ? `${manualActionNote.replace(/^manual application required:\s*/i, '')} Open the job posting and apply there. Update the tracker only after you have applied.`
                        : application.status === 'submitted'
                          ? 'This application is marked as submitted in your tracker.'
                          : 'This application is still in your tracker. Open the job posting to apply, then update its status after you submit it.'}</p>
                    </div>
                  </CardContent>
                </Card>

                <Card variant="glass-panel">
                  <CardHeader><CardTitle>Quick actions</CardTitle></CardHeader>
                  <CardContent className="flex flex-col gap-2">
                    {job?.url && <a href={job.url} target="_blank" rel="noreferrer"><Button variant="outline" className="w-full"><Briefcase className="h-4 w-4" /> View Job</Button></a>}
                    <Button variant="outline" className="w-full" onClick={() => void generateDocuments()} loading={action === 'documents'}><FileText className="h-4 w-4" /> Generate Documents</Button>
                    <Button variant="outline" className="w-full" onClick={() => void generateInterviewPrep()} loading={action === 'prep'}><Sparkles className="h-4 w-4" /> Interview Preparation</Button>
                    {documents.length > 0 && <Button variant="outline" className="w-full" onClick={() => void Promise.all(documents.map(downloadDocument))}><Download className="h-4 w-4" /> Download Documents</Button>}
                  </CardContent>
                </Card>
              </div>
            </div>
          </TabsContent>

          {/* Company Research Tab */}
          <TabsContent value="research">
            <CompanyResearchPanel
              applicationId={applicationId!}
              jobTitle={job?.title}
              companyName={job?.company ?? undefined}
            />
          </TabsContent>

          {/* Contacts Tab */}
          <TabsContent value="contacts">
            <ContactsPanel applicationId={applicationId!} />
          </TabsContent>

          {/* Reminders Tab */}
          <TabsContent value="reminders">
            <RemindersPanel applicationId={applicationId!} />
          </TabsContent>

          {/* Checklist Tab */}
          <TabsContent value="checklist">
            <ChecklistPanel applicationId={applicationId!} />
          </TabsContent>

          {/* History Tab */}
          <TabsContent value="history">
            <HistoryPanel applicationId={applicationId!} />
          </TabsContent>

          {/* Auto-Apply Tab */}
          <TabsContent value="auto_apply">
            <AutoApplyLogPanel autoApplyLog={autoApplyLog} />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}

// Auto-Apply Log Panel Component
function AutoApplyLogPanel({
  autoApplyLog,
}: {
  autoApplyLog: AutoApplyLog | null
}) {
  const [confirming, setConfirming] = useState(false)

  if (!autoApplyLog) {
    return (
      <div className="space-y-6">
        <Card variant="glass-panel">
          <CardContent className="py-12 text-center empty-state">
            <div className="empty-state-icon icon-bg-slate">
              <Zap className="h-12 w-12" style={{ color: 'var(--accent-slate)' }} />
            </div>
            <h3 className="empty-state-title">No auto-apply log found</h3>
            <p className="empty-state-description">
              This application was not created through the auto-apply workflow, or the auto-apply log is not available.
            </p>
            <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
              Auto-apply logs are created when you trigger the auto-apply process from the Job Detail page or Auto-Apply settings page.
            </p>
          </CardContent>
        </Card>
      </div>
    )
  }

  const statusLabel = autoApplyStatusLabels[autoApplyLog.status] || autoApplyLog.status
  const statusVariant = autoApplyStatusVariants[autoApplyLog.status] || 'badge-slate'
  const isTerminal = autoApplyTerminalStatuses.includes(autoApplyLog.status)
  const isAwaitingReview = autoApplyLog.status === 'awaiting_user_review'
  const isPrepared = autoApplyLog.status === 'prepared'
  const isReadyToSubmit = autoApplyLog.status === 'ready_to_submit'
  const canConfirm = isAwaitingReview || isPrepared || isReadyToSubmit

  // Calculate pipeline progress
  const currentIndex = autoApplyPipelineOrder.indexOf(autoApplyLog.status)

  const handleConfirmSubmit = async () => {
    setConfirming(true)
    try {
      await autoApplyApi.confirmSubmit(autoApplyLog.id)
      toast.success('Submission confirmed! The application will be submitted.')
      // Refresh the page to get updated status
      window.location.reload()
    } catch (error: any) {
      toast.error(error?.response?.data?.detail || 'Could not confirm submission')
    } finally {
      setConfirming(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Status Header */}
      <Card variant="glass-panel">
        <CardContent className="p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-3">
                <Badge variant={statusVariant as any} className="px-3 py-1.5 text-sm font-semibold">{statusLabel}</Badge>
                {autoApplyLog.portal_provider && (
                  <Badge variant="slate" className="px-2.5 py-1 text-xs font-medium">{autoApplyLog.portal_provider}</Badge>
                )}
              </div>
              <p className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                Job: {autoApplyLog.job?.title || 'Unknown'} at {autoApplyLog.job?.company || 'Unknown'}
              </p>
              <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
                Started: {formatDate(autoApplyLog.started_at)} {autoApplyLog.completed_at ? `• Completed: ${formatDate(autoApplyLog.completed_at)}` : ''}
              </p>
            </div>
            {canConfirm && !isTerminal && (
              <Button onClick={handleConfirmSubmit} loading={confirming} className="w-full sm:w-auto">
                <Send className="h-4 w-4 mr-2" />
                Confirm & Submit
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Pipeline Progress */}
      <Card variant="glass-panel">
        <CardHeader>
          <CardTitle>Auto-Apply Pipeline Progress</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {autoApplyPipelineOrder.map((stepStatus, index) => {
              const isCompleted = index < currentIndex
              const isCurrent = index === currentIndex
              const stepLabel = autoApplyStatusLabels[stepStatus]
              const stepVariant = autoApplyStatusVariants[stepStatus]

              return (
                <div key={stepStatus} className="flex items-center gap-4">
                  <div className="flex flex-col items-center shrink-0">
                    <div
                      className={`w-3 h-3 rounded-full border-2 transition-all ${
                        isCompleted ? 'bg-primary-500 border-primary-500' :
                        isCurrent ? 'bg-primary-500 border-primary-500 animate-pulse' :
                        'bg-white border-gray-300'
                      }`}
                      style={{
                        backgroundColor: isCompleted ? 'var(--accent-blue)' : isCurrent ? 'var(--accent-blue)' : 'white',
                        borderColor: isCompleted ? 'var(--accent-blue)' : isCurrent ? 'var(--accent-blue)' : 'var(--glass-border)'
                      }}
                    />
                    {index < autoApplyPipelineOrder.length - 1 && (
                      <div
                        className={`mt-1 h-8 w-px ${isCompleted ? 'bg-primary-200' : 'bg-gray-200'}`}
                        style={{ backgroundColor: isCompleted ? 'var(--accent-blue)' : 'var(--glass-border-subtle)' }}
                      />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className={`text-sm font-medium ${isCompleted || isCurrent ? '' : 'text-gray-400'}`} style={{ color: isCompleted || isCurrent ? 'var(--text-primary)' : 'var(--text-muted)' }}>
                      {stepLabel}
                    </p>
                    {isCurrent && !isTerminal && (
                      <p className="text-xs" style={{ color: 'var(--accent-blue)' }}>Current step</p>
                    )}
                    {isCompleted && (
                      <p className="text-xs" style={{ color: 'var(--accent-green)' }}>Completed</p>
                    )}
                  </div>
                  {isCurrent && (
                    <Badge variant={stepVariant as any} className="px-2.5 py-1 text-xs font-medium shrink-0">
                      {isTerminal ? 'Done' : 'In Progress'}
                    </Badge>
                  )}
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {/* Details */}
      <div className="content-grid">
        <Card variant="glass-panel">
          <CardHeader>
            <CardTitle>Eligibility & Scoring</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Eligibility Check</p>
              <p className="mt-1 font-medium">
                {autoApplyLog.eligibility_passed === true ? (
                  <span style={{ color: 'var(--accent-green)' }}>Passed</span>
                ) : autoApplyLog.eligibility_passed === false ? (
                  <span style={{ color: 'var(--accent-red)' }}>Failed</span>
                ) : (
                  <span style={{ color: 'var(--text-tertiary)' }}>Not run</span>
                )}
              </p>
            </div>
            {autoApplyLog.eligibility_reasons.length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Eligibility Reasons</p>
                <ul className="mt-1 list-disc list-inside space-y-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                  {autoApplyLog.eligibility_reasons.map((reason, i) => (
                    <li key={i}>{reason}</li>
                  ))}
                </ul>
              </div>
            )}
            {autoApplyLog.job_score != null && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Job Match Score</p>
                <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{autoApplyLog.job_score}%</p>
              </div>
            )}
            {autoApplyLog.min_score_threshold != null && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Minimum Threshold</p>
                <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{autoApplyLog.min_score_threshold}%</p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card variant="glass-panel">
          <CardHeader>
            <CardTitle>Submission Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {autoApplyLog.portal_url && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Portal URL</p>
                <a
                  className="mt-1 inline-block break-all underline"
                  href={autoApplyLog.portal_url}
                  target="_blank"
                  rel="noreferrer"
                  style={{ color: 'var(--accent-blue)' }}
                >
                  {autoApplyLog.portal_url}
                </a>
              </div>
            )}
            {autoApplyLog.portal_application_id && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Portal Application ID</p>
                <p className="mt-1 font-medium font-mono" style={{ color: 'var(--text-primary)' }}>{autoApplyLog.portal_application_id}</p>
              </div>
            )}
            {autoApplyLog.cv_document_id && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>CV Document ID</p>
                <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{autoApplyLog.cv_document_id}</p>
              </div>
            )}
            {autoApplyLog.cover_letter_document_id && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Cover Letter Document ID</p>
                <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{autoApplyLog.cover_letter_document_id}</p>
              </div>
            )}
            {autoApplyLog.submission_response && Object.keys(autoApplyLog.submission_response).length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Submission Response</p>
                <pre className="mt-1 text-xs p-3 rounded-lg overflow-x-auto font-mono" style={{
                  background: 'var(--accent-slate-bg)',
                  color: 'var(--accent-slate)',
                  border: '1px solid var(--accent-slate-border)'
                }}>
                  {JSON.stringify(autoApplyLog.submission_response, null, 2)}
                </pre>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Error Information */}
      {autoApplyLog.error_message && (
        <Card variant="glass-panel" className="border-red-200" style={{ borderColor: 'var(--accent-red-border)', background: 'var(--accent-red-bg)' }}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-[var(--accent-red)]">
              <AlertCircle className="h-5 w-5" />
              Error Details
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--accent-red)' }}>Error Stage</p>
              <p className="mt-1 font-medium" style={{ color: 'var(--accent-red)' }}>{autoApplyLog.error_stage || 'Unknown'}</p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--accent-red)' }}>Error Message</p>
              <p className="mt-1" style={{ color: 'var(--accent-red)' }}>{autoApplyLog.error_message}</p>
            </div>
            {autoApplyLog.retry_count > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--accent-red)' }}>Retry Count</p>
                <p className="mt-1 font-medium" style={{ color: 'var(--accent-red)' }}>{autoApplyLog.retry_count} / {autoApplyLog.max_retries}</p>
              </div>
            )}
            {autoApplyLog.status === 'failed' && autoApplyLog.retry_count < autoApplyLog.max_retries && (
              <Button variant="outline" size="sm" onClick={() => autoApplyApi.retry(autoApplyLog.id)}>
                <RefreshCw className="h-4 w-4 mr-2" />
                Retry Auto-Apply
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      {/* Eligibility Details (collapsible) */}
      {autoApplyLog.eligibility_details && Object.keys(autoApplyLog.eligibility_details).length > 0 && (
        <Card variant="glass-panel">
          <CardHeader>
            <CardTitle>Detailed Eligibility Analysis</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="text-xs p-3 rounded-lg overflow-x-auto font-mono" style={{
              background: 'var(--accent-slate-bg)',
              color: 'var(--accent-slate)',
              border: '1px solid var(--accent-slate-border)'
            }}>
              {JSON.stringify(autoApplyLog.eligibility_details, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
