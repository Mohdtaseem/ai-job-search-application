import { useEffect, useState } from 'react'
import { api, pollTaskStatus } from '../lib/api'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/Select'
import { Badge } from '../components/ui/Badge'
import { FileText, Download, Brain, Search, ExternalLink, Code, Trash2, AlertTriangle } from 'lucide-react'
import { toast } from 'react-hot-toast'
import type { GeneratedDocument } from '../types'

// JSON Viewer Modal for interview_prep preview
function JsonViewerModal({ content, onClose }: { content: Record<string, unknown>; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" style={{
      background: 'rgba(38, 50, 71, 0.25)',
      backdropFilter: 'blur(8px)',
      WebkitBackdropFilter: 'blur(8px)',
      padding: 'var(--space-4)'
    }}>
      <Card variant="glass-strong" className="max-w-4xl w-full max-h-[90vh] flex flex-col animate-scale-in">
        <CardHeader className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-[var(--text-primary)]">
            <Brain className="h-5 w-5 text-[var(--accent-purple)]" />
            Interview Prep Preview
          </CardTitle>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <ExternalLink className="h-4 w-4" />
          </Button>
        </CardHeader>
        <CardContent className="p-4 overflow-auto flex-1">
          <pre className="p-4 rounded-xl text-xs overflow-x-auto max-h-[60vh] font-mono" style={{
            background: 'var(--accent-slate-bg)',
            color: 'var(--accent-slate)',
            border: '1px solid var(--accent-slate-border)'
          }}>
            {JSON.stringify(content, null, 2)}
          </pre>
        </CardContent>
      </Card>
    </div>
  )
}

// Delete Confirmation Modal
function DeleteConfirmationModal({
  isOpen,
  onClose,
  onConfirm,
  isLoading
}: {
  isOpen: boolean
  onClose: () => void
  onConfirm: () => void
  isLoading: boolean
}) {
  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" style={{
      background: 'rgba(38, 50, 71, 0.25)',
      backdropFilter: 'blur(8px)',
      WebkitBackdropFilter: 'blur(8px)',
      padding: 'var(--space-4)'
    }}>
      <Card variant="glass-strong" className="w-full max-w-md animate-scale-in">
        <CardHeader className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-[var(--text-primary)]">
            <AlertTriangle className="h-5 w-5 text-[var(--accent-red)]" />
            Delete Document?
          </CardTitle>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <ExternalLink className="h-4 w-4" />
          </Button>
        </CardHeader>
        <CardContent className="p-4">
          <p className="text-sm mb-6" style={{ color: 'var(--text-secondary)' }}>
            Are you sure you want to permanently delete this document? This action cannot be undone.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" size="sm" onClick={onClose} disabled={isLoading}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={onConfirm} loading={isLoading} className="bg-[var(--accent-red)] hover:bg-[var(--accent-red)]/90">
              <Trash2 className="h-4 w-4 mr-1" />
              Delete
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export function DocumentsPage() {
  const [documents, setDocuments] = useState<GeneratedDocument[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState<string | null>(null)
  const [previewContent, setPreviewContent] = useState<Record<string, unknown> | null>(null)
  const [deletingDocId, setDeletingDocId] = useState<string | null>(null)
  const [docToDelete, setDocToDelete] = useState<GeneratedDocument | null>(null)

  // Helper to determine MIME type based on document type
  const getMimeType = (doc: GeneratedDocument): string => {
    return doc.document_type === 'interview_prep' ? 'application/json' : 'application/pdf'
  }

  // Helper to determine filename based on document type
  const getFilename = (doc: GeneratedDocument, contentDisposition?: string): string => {
    let filename = `${doc.document_type}-${doc.id}.${doc.document_type === 'interview_prep' ? 'json' : 'pdf'}`
    if (contentDisposition) {
      const match = contentDisposition.match(/filename="?([^"]+)"?/)
      if (match) filename = match[1]
    }
    return filename
  }

  // Helper to download a document via the secure API endpoint
  const downloadDocument = async (doc: GeneratedDocument) => {
    try {
      const response = await api.get(`/documents/${doc.id}/download`, {
        responseType: 'blob',
      })

      const contentDisposition = response.headers['content-disposition']
      const filename = getFilename(doc, contentDisposition)
      const mimeType = getMimeType(doc)

      // Create blob URL and trigger download
      const blob = new Blob([response.data], { type: mimeType })
      const blobUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(blobUrl)

      toast.success('Document downloaded')
    } catch (error: any) {
      const status = error?.response?.status
      if (status === 401) {
        toast.error('Please log in to download this document')
      } else if (status === 403) {
        toast.error('Access denied to this document')
      } else if (status === 404) {
        toast.error('Document not found')
      } else {
        toast.error('Failed to download document')
      }
    }
  }

  // Helper to preview a document via the secure API endpoint
  const previewDocument = async (doc: GeneratedDocument) => {
    if (doc.document_type === 'interview_prep') {
      // For interview prep, show JSON viewer modal with content_json
      if (doc.content_json && Object.keys(doc.content_json).length > 0) {
        setPreviewContent(doc.content_json)
      } else {
        // Fallback: fetch from server if not in content_json
        try {
          const response = await api.get(`/documents/${doc.id}/download`, {
            params: { preview: true },
            responseType: 'blob',
          })
          const text = await response.data.text()
          const jsonContent = JSON.parse(text)
          setPreviewContent(jsonContent)
        } catch {
          toast.error('Failed to load interview prep content')
        }
      }
      return
    }

    // For CV and Cover Letter, open PDF preview
    try {
      const response = await api.get(`/documents/${doc.id}/download`, {
        params: { preview: true },
        responseType: 'blob',
      })

      const blob = new Blob([response.data], { type: 'application/pdf' })
      const blobUrl = URL.createObjectURL(blob)
      const newWindow = window.open(blobUrl, '_blank')

      // Revoke blob URL after a delay to allow the new window to load
      if (newWindow) {
        setTimeout(() => URL.revokeObjectURL(blobUrl), 5000)
      } else {
        // Popup blocked, revoke immediately and show fallback
        URL.revokeObjectURL(blobUrl)
        toast.error('Popup blocked. Please allow popups to preview documents.')
      }

      toast.success('Opening preview...')
    } catch (error: any) {
      const status = error?.response?.status
      if (status === 401) {
        toast.error('Please log in to preview this document')
      } else if (status === 403) {
        toast.error('Access denied to this document')
      } else if (status === 404) {
        toast.error('Document not found')
      } else {
        toast.error('Failed to preview document')
      }
    }
  }

  // Delete document function
  const handleDeleteClick = (doc: GeneratedDocument) => {
    setDocToDelete(doc)
  }

  const confirmDelete = async () => {
    if (!docToDelete) return
    try {
      setDeletingDocId(docToDelete.id)
      await api.delete(`/documents/${docToDelete.id}`)
      toast.success('Document deleted')
      fetchDocuments()
      // Invalidate dashboard stats so the document count updates
      window.dispatchEvent(new CustomEvent('dashboard-stats-invalidated'))
    } catch (error: any) {
      const status = error?.response?.status
      if (status === 401) {
        toast.error('Please log in to delete this document')
      } else if (status === 403) {
        toast.error('Access denied to this document')
      } else if (status === 404) {
        toast.error('Document not found')
      } else {
        toast.error('Failed to delete document')
      }
    } finally {
      setDeletingDocId(null)
      setDocToDelete(null)
    }
  }

  const cancelDelete = () => {
    setDocToDelete(null)
  }

  useEffect(() => {
    fetchDocuments()
  }, [])

  const fetchDocuments = async () => {
    setLoading(true)
    try {
      await api.get('/documents').then((res) => setDocuments(res.data))
    } catch {
      toast.error('Failed to load documents')
    } finally {
      setLoading(false)
    }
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
            toast.loading('Generating document...', { id: jobId })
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

  const handleGenerateCV = async (jobId: string) => {
    setGenerating(`cv-${jobId}`)
    try {
      const response = await api.post(`/documents/cv/${jobId}`)
      if (response.data.status === 'queued') {
        toast.loading('Generating CV...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('CV generated', { id: response.data.job_id })
            fetchDocuments()
            setGenerating(null)
          },
          (msg) => {
            toast.error(msg, { id: response.data.job_id })
            setGenerating(null)
          }
        )
      }
    } catch {
      toast.error('Failed to generate CV')
      setGenerating(null)
    }
  }

  const handleGenerateCoverLetter = async (jobId: string) => {
    setGenerating(`cl-${jobId}`)
    try {
      const response = await api.post(`/documents/cover-letter/${jobId}`)
      if (response.data.status === 'queued') {
        toast.loading('Generating cover letter...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Cover letter generated', { id: response.data.job_id })
            fetchDocuments()
            setGenerating(null)
          },
          (msg) => {
            toast.error(msg, { id: response.data.job_id })
            setGenerating(null)
          }
        )
      }
    } catch {
      toast.error('Failed to generate cover letter')
      setGenerating(null)
    }
  }

  const handleGenerateInterviewPrep = async (jobId: string) => {
    setGenerating(`prep-${jobId}`)
    try {
      const response = await api.post(`/documents/interview-prep/${jobId}`)
      if (response.data.status === 'queued') {
        toast.loading('Generating interview prep...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Interview prep generated', { id: response.data.job_id })
            fetchDocuments()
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

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'cv': return FileText
      case 'cover_letter': return FileText
      case 'interview_prep': return Brain
      default: return FileText
    }
  }

  const getTypeLabel = (type: string) => {
    switch (type) {
      case 'cv': return 'CV'
      case 'cover_letter': return 'Cover Letter'
      case 'interview_prep': return 'Interview Prep'
      default: return type
    }
  }

  const getPreviewButtonLabel = (type: string) => {
    return type === 'interview_prep' ? 'View JSON' : 'View PDF'
  }

  const getPreviewButtonIcon = (type: string) => {
    return type === 'interview_prep' ? Code : ExternalLink
  }

  const getTypeVariant = (type: string) => {
    switch (type) {
      case 'cv': return 'badge-blue'
      case 'cover_letter': return 'badge-green'
      case 'interview_prep': return 'badge-purple'
      default: return 'badge-slate'
    }
  }

  const getTypeIconBg = (type: string) => {
    switch (type) {
      case 'cv': return 'icon-bg-blue'
      case 'cover_letter': return 'icon-bg-green'
      case 'interview_prep': return 'icon-bg-purple'
      default: return 'icon-bg-slate'
    }
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Documents</h1>
            <p className="page-description">AI-generated application documents</p>
          </div>
        </div>

        <Card variant="glass-panel">
          <CardHeader>
            <CardTitle>Generated Documents</CardTitle>
            <CardDescription>Your AI-generated CVs, cover letters, and interview prep materials</CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="flex items-center justify-center h-64">
                <div className="loading-spinner" />
              </div>
            ) : documents.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon icon-bg-slate">
                  <FileText className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                </div>
                <h3 className="empty-state-title">No documents yet</h3>
                <p className="empty-state-description">Generate tailored documents for your applications</p>
              </div>
            ) : (
              <div className="space-y-3">
                {documents.map((doc) => (
                  <div key={doc.id} className="glass-panel p-4 transition-all hover:glass-hover" style={{ borderColor: 'var(--glass-border)' }}>
                    <div className="flex items-center justify-between gap-4">
                      <div className="flex items-center gap-4">
                        <div className={`${getTypeIconBg(doc.document_type)} p-2 rounded-lg`}>
                          {(() => {
                            const IconComponent = getTypeIcon(doc.document_type)
                            return <IconComponent className="h-5 w-5" style={{ color: 'inherit' }} />
                          })()}
                        </div>
                        <div>
                          <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>
                            {getTypeLabel(doc.document_type)}
                          </h4>
                          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                            Generated {formatDate(doc.created_at)}
                          </p>
                          {doc.application_id && (
                            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                              For application: {doc.application_id.slice(0, 8)}...
                            </p>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={getTypeVariant(doc.document_type) as any} className="text-xs">
                          {getTypeLabel(doc.document_type)}
                        </Badge>
                        <Button variant="outline" size="sm" onClick={() => previewDocument(doc)}>
                          {(() => {
                            const IconComponent = getPreviewButtonIcon(doc.document_type)
                            return <IconComponent className="h-4 w-4 mr-1" />
                          })()}
                          {getPreviewButtonLabel(doc.document_type)}
                        </Button>
                        {doc.latex_source_path && (
                          <Button variant="outline" size="sm" onClick={() => window.open(doc.latex_source_path!, '_blank')}>
                            <Search className="h-4 w-4 mr-1" /> View LaTeX
                          </Button>
                        )}
                        <Button variant="ghost" size="sm" onClick={() => downloadDocument(doc)}>
                          <Download className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleDeleteClick(doc)}
                          className="text-slate-400 hover:text-red-500 hover:bg-red-50"
                          title="Delete document"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </div>
                    {doc.content_json && Object.keys(doc.content_json).length > 0 && (
                      <details className="mt-3">
                        <summary className="text-sm cursor-pointer" style={{ color: 'var(--text-tertiary)' }}>View content (JSON)</summary>
                        <pre className="mt-2 p-3 rounded-xl text-xs overflow-x-auto max-h-64 font-mono" style={{
                          background: 'var(--accent-slate-bg)',
                          color: 'var(--accent-slate)',
                          border: '1px solid var(--accent-slate-border)'
                        }}>
                          {JSON.stringify(doc.content_json, null, 2)}
                        </pre>
                      </details>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* JSON Viewer Modal for Interview Prep */}
        {previewContent && (
          <JsonViewerModal content={previewContent} onClose={() => setPreviewContent(null)} />
        )}

        <Card variant="glass-panel">
          <CardHeader>
            <CardTitle>Generate New Documents</CardTitle>
            <CardDescription>Create tailored CVs, cover letters, and interview prep for specific jobs</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="content-grid">
              <div className="glass-subtle p-6 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 icon-bg-blue rounded-lg">
                    <FileText className="h-6 w-6" style={{ color: 'inherit' }} />
                  </div>
                  <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>Tailored CV</h4>
                </div>
                <p className="text-sm mb-4" style={{ color: 'var(--text-tertiary)' }}>Generate a CV tailored to a specific job posting</p>
                <JobSelector onGenerate={(jobId) => handleGenerateCV(jobId)} loading={!!generating?.startsWith('cv-')} buttonText="Generate CV" />
              </div>

              <div className="glass-subtle p-6 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 icon-bg-green rounded-lg">
                    <FileText className="h-6 w-6" style={{ color: 'inherit' }} />
                  </div>
                  <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>Cover Letter</h4>
                </div>
                <p className="text-sm mb-4" style={{ color: 'var(--text-tertiary)' }}>Generate a tailored cover letter for a job</p>
                <JobSelector onGenerate={(jobId) => handleGenerateCoverLetter(jobId)} loading={!!generating?.startsWith('cl-')} buttonText="Generate Cover Letter" />
              </div>

              <div className="glass-subtle p-6 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 icon-bg-purple rounded-lg">
                    <Brain className="h-6 w-6" style={{ color: 'inherit' }} />
                  </div>
                  <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>Interview Prep</h4>
                </div>
                <p className="text-sm mb-4" style={{ color: 'var(--text-tertiary)' }}>Generate interview preparation materials</p>
                <JobSelector onGenerate={(jobId) => handleGenerateInterviewPrep(jobId)} loading={!!generating?.startsWith('prep-')} buttonText="Generate Prep" />
              </div>
            </div>
          </CardContent>
        </Card>
        {/* Delete Confirmation Modal */}
        {docToDelete && (
          <DeleteConfirmationModal
            isOpen={!!docToDelete}
            onClose={cancelDelete}
            onConfirm={confirmDelete}
            isLoading={deletingDocId === docToDelete.id}
          />
        )}
      </div>
    </div>
  )
}

function JobSelector({ onGenerate, loading, buttonText }: { onGenerate: (jobId: string) => void; loading: boolean; buttonText: string }) {
  const [jobs, setJobs] = useState<any[]>([])
  const [selectedJob, setSelectedJob] = useState<string>('')
  const [jobLoading, setJobLoading] = useState(true)

  useEffect(() => {
    const fetchJobs = async () => {
      try {
        const res = await api.get('/jobs/saved?limit=100')
        setJobs(res.data.filter((j: any) => j.job))
      } catch {
        // Ignore
      } finally {
        setJobLoading(false)
      }
    }
    fetchJobs()
  }, [])

  if (jobLoading) {
    return <div className="h-10 flex items-center justify-center"><div className="loading-spinner" style={{ width: '1.5rem', height: '1.5rem', borderWidth: '2px' }} /></div>
  }

  if (jobs.length === 0) {
    return <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>No saved jobs available. <a href="/jobs" className="underline" style={{ color: 'var(--accent-blue)' }}>Add a job first</a></p>
  }

  return (
    <div className="space-y-2">
      <Select
        value={selectedJob}
        onValueChange={(value) => setSelectedJob(value)}
        className="w-full"
      >
        <option value="">Select a saved job...</option>
        {jobs.map((job) => (
          <option key={job.id} value={job.job_id}>
            {job.job?.title} at {job.job?.company}
          </option>
        ))}
      </Select>
      <Button onClick={() => onGenerate(selectedJob)} disabled={!selectedJob || loading} loading={loading} className="w-full" variant="primary">
        {buttonText}
      </Button>
    </div>
  )
}