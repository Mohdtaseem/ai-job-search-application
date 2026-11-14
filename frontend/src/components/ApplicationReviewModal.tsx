import { useEffect, useState } from 'react'
import { api, pollTaskStatus } from '../lib/api'
import { X, FileText, Check, AlertCircle } from 'lucide-react'
import { Button } from './ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from './ui/Card'
import { toast } from 'react-hot-toast'
import type { Application } from '../types'

interface ApplicationReviewModalProps {
  application: Application
  isOpen: boolean
  onClose: () => void
  onSubmit: () => void
}

export function ApplicationReviewModal({ application, isOpen, onClose, onSubmit }: ApplicationReviewModalProps) {
  const [loading, setLoading] = useState(false)
  const [generatingDocuments, setGeneratingDocuments] = useState(false)
  const [documents, setDocuments] = useState<{ cv_url?: string; cover_letter_url?: string; interview_prep_url?: string }>({})
  const [error, setError] = useState<string | null>(null)
  const [manualJobUrl, setManualJobUrl] = useState<string | null>(null)

  useEffect(() => {
    if (isOpen) {
      fetchDocuments()
    }
  }, [isOpen, application.id])

  const fetchDocuments = async () => {
    try {
      const res = await api.get(`/documents/application/${application.id}`)
      setDocuments(res.data)
      return res.data
    } catch {
      setError('Failed to load generated documents')
      return null
    }
  }

  const queueDocumentGeneration = async () => {
    setError(null)
    setGeneratingDocuments(true)
    try {
      setError('Generating your tailored CV and cover letter. This may take a minute.')
      const queued = await api.post(`/documents/application/${application.id}`)
      if (!queued.data?.job_id) throw new Error('The document generation task could not be queued.')
      const task = await pollTaskStatus(queued.data.job_id)
      if (task.result?.status === 'error') {
        throw new Error(task.result.message || 'Document generation failed.')
      }
      const generated = await fetchDocuments()
      if (!generated?.cv_url || !generated?.cover_letter_url) {
        throw new Error('The task finished, but the CV and cover letter are not available yet. Please retry.')
      }
      setError('Your documents are ready. Review both before confirming submission.')
      toast.success('Application documents are ready to review')
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Could not generate documents. Please try again.')
    } finally {
      setGeneratingDocuments(false)
    }
  }

  // Helper to preview a document via the secure API endpoint
  const previewDocument = async (url: string | undefined) => {
    if (!url) return
    try {
      const response = await api.get(url, {
        params: { preview: true },
        responseType: 'blob',
      })

      const blob = new Blob([response.data], { type: 'application/pdf' })
      const blobUrl = URL.createObjectURL(blob)
      const newWindow = window.open(blobUrl, '_blank')

      if (newWindow) {
        setTimeout(() => URL.revokeObjectURL(blobUrl), 5000)
      } else {
        URL.revokeObjectURL(blobUrl)
        toast.error('Popup blocked. Please allow popups to preview documents.')
      }
    } catch (err: any) {
      const status = err?.response?.status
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

  const handleConfirmSubmit = async () => {
    setLoading(true)
    setError(null)
    setManualJobUrl(null)
    try {
      const response = await api.post(`/jobs/applications/${application.id}/submit`)
      const result = response.data
      if (result?.status === 'needs_documents') {
        await queueDocumentGeneration()
        return
      }
      if (result?.status === 'manual_required') {
        setError(result.message || 'This portal requires a manual application.')
        setManualJobUrl(result.job_url || null)
        return
      }
      if (result?.status !== 'submitted') {
        throw new Error(result?.message || 'The portal did not confirm submission')
      }
      toast.success(result.email_notification_sent
        ? 'Application submitted successfully. Email notification sent.'
        : 'Application submitted successfully. Email notification could not be sent; check SMTP settings.')
      onSubmit()
      onClose()
    } catch (err: any) {
      const message = err?.response?.data?.detail || err?.response?.data?.message || (err instanceof Error ? err.message : 'Failed to submit application')
      setError(message)
    } finally {
      setLoading(false)
    }
  }

  const handleMarkManualSubmitted = async () => {
    setLoading(true)
    try {
      const response = await api.patch(`/jobs/applications/${application.id}`, { status: 'submitted' })
      toast.success(response.data.email_notification_sent
        ? 'Application tracker updated. Email notification sent.'
        : 'Application tracker updated. Email notification could not be sent; check SMTP settings.')
      onSubmit()
      onClose()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Could not update the application tracker')
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white rounded-xl shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">Review Application</h3>
            <p className="text-sm text-gray-500">
              {application.job?.title} at {application.job?.company}
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <X className="h-5 w-5" />
          </Button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {/* Job Details */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Job Details</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-gray-500">Position:</span>
                  <p className="font-medium">{application.job?.title}</p>
                </div>
                <div>
                  <span className="text-gray-500">Company:</span>
                  <p className="font-medium">{application.job?.company}</p>
                </div>
                <div>
                  <span className="text-gray-500">Location:</span>
                  <p className="font-medium">{application.job?.location || 'Remote'}</p>
                </div>
                <div>
                  <span className="text-gray-500">Status:</span>
                  <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-700">
                    {application.status.replace('_', ' ')}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* CV Preview */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <FileText className="h-4 w-4" />
                CV
              </CardTitle>
            </CardHeader>
            <CardContent>
              {documents.cv_url ? (
                <div className="space-y-2">
                  <button
                    onClick={() => previewDocument(documents.cv_url)}
                    className="flex items-center gap-2 text-primary-600 hover:text-primary-500 focus:outline-none focus:underline"
                  >
                    <FileText className="h-5 w-5" />
                    View Generated CV
                  </button>
                  <p className="text-sm text-gray-500">Review the tailored CV before submitting</p>
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <FileText className="h-12 w-12 mx-auto mb-2 opacity-50" />
                  <p>{generatingDocuments ? 'Generating CV…' : 'No CV generated yet'}</p>
                  <Button variant="outline" size="sm" className="mt-2" onClick={queueDocumentGeneration} disabled={generatingDocuments}>
                    Generate CV
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Cover Letter Preview */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <FileText className="h-4 w-4" />
                Cover Letter
              </CardTitle>
            </CardHeader>
            <CardContent>
              {documents.cover_letter_url ? (
                <div className="space-y-2">
                  <button
                    onClick={() => previewDocument(documents.cover_letter_url)}
                    className="flex items-center gap-2 text-primary-600 hover:text-primary-500 focus:outline-none focus:underline"
                  >
                    <FileText className="h-5 w-5" />
                    View Generated Cover Letter
                  </button>
                  <p className="text-sm text-gray-500">Review the tailored cover letter before submitting</p>
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <FileText className="h-12 w-12 mx-auto mb-2 opacity-50" />
                  <p>{generatingDocuments ? 'Generating cover letter…' : 'No cover letter generated yet'}</p>
                  <Button variant="outline" size="sm" className="mt-2" onClick={queueDocumentGeneration} disabled={generatingDocuments}>
                    Generate Cover Letter
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Application Notes */}
          {application.cover_letter_text && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Cover Letter Text</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-gray-700 whitespace-pre-wrap">{application.cover_letter_text}</p>
              </CardContent>
            </Card>
          )}

          {/* Error Message */}
          {error && (
            <div className={`flex items-center gap-2 p-3 rounded-lg text-sm ${generatingDocuments ? 'bg-blue-50 text-blue-700' : 'bg-red-50 text-red-700'}`}>
              <AlertCircle className="h-5 w-5 flex-shrink-0" />
              <div>
                <p>{error}</p>
                {manualJobUrl && (
                  <div className="mt-2 flex flex-wrap items-center gap-3">
                    <a href={manualJobUrl} target="_blank" rel="noreferrer" className="underline font-medium">
                      Open job application page
                    </a>
                    <button type="button" onClick={handleMarkManualSubmitted} className="underline font-medium" disabled={loading}>
                      I applied manually; update tracker
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Submission Checklist */}
          <Card className="bg-green-50 border-green-200">
            <CardContent className="space-y-3">
              <h4 className="font-medium text-green-800">Submission Checklist</h4>
              <ul className="space-y-2 text-sm text-green-700">
                <li className="flex items-center gap-2">
                  {documents.cv_url ? <Check className="h-4 w-4 text-green-600 flex-shrink-0" /> : <AlertCircle className="h-4 w-4 text-gray-400 flex-shrink-0" />}
                  {documents.cv_url ? 'CV generated; review it before submitting' : 'CV not generated yet'}
                </li>
                <li className="flex items-center gap-2">
                  {documents.cover_letter_url ? <Check className="h-4 w-4 text-green-600 flex-shrink-0" /> : <AlertCircle className="h-4 w-4 text-gray-400 flex-shrink-0" />}
                  {documents.cover_letter_url ? 'Cover letter generated; review it before submitting' : 'Cover letter not generated yet'}
                </li>
                <li className="flex items-center gap-2">
                  <Check className="h-4 w-4 text-green-600 flex-shrink-0" />
                  Job details verified
                </li>
                <li className="flex items-center gap-2">
                  {documents.cv_url && documents.cover_letter_url ? <Check className="h-4 w-4 text-green-600 flex-shrink-0" /> : <AlertCircle className="h-4 w-4 text-gray-400 flex-shrink-0" />}
                  {documents.cv_url && documents.cover_letter_url ? 'Documents ready for your review' : 'Documents required before submission'}
                </li>
              </ul>
            </CardContent>
          </Card>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 p-4 border-t border-gray-200">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button variant="primary" onClick={handleConfirmSubmit} loading={loading} disabled={generatingDocuments || !documents.cv_url || !documents.cover_letter_url}>
            <Check className="h-4 w-4 mr-1" />
            {documents.cv_url && documents.cover_letter_url ? 'Confirm Submission' : 'Generate documents first'}
          </Button>
        </div>
      </div>
    </div>
  )
}
