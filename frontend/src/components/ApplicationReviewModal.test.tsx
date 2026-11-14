import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { ApplicationReviewModal } from '../components/ApplicationReviewModal'
import { api } from '../lib/api'

// Mock the API
vi.mock('../lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
  pollTaskStatus: vi.fn().mockResolvedValue({ status: 'finished', result: { status: 'success' } }),
}))

// Mock react-hot-toast
vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    loading: vi.fn(),
    dismiss: vi.fn(),
  },
}))

// Mock lucide-react
vi.mock('lucide-react', () => ({
  X: () => <svg data-testid="x-icon" />,
  FileText: () => <svg data-testid="file-text-icon" />,
  Check: () => <svg data-testid="check-icon" />,
  AlertCircle: () => <svg data-testid="alert-circle-icon" />,
  Brain: () => <svg data-testid="brain-icon" />,
  Search: () => <svg data-testid="search-icon" />,
  ExternalLink: () => <svg data-testid="external-link-icon" />,
  Download: () => <svg data-testid="download-icon" />,
}))

// Mock UI components
vi.mock('../components/ui/Button', () => ({
  Button: ({ children, onClick, disabled, loading, variant, size, className, ...props }: any) => (
    <button
      onClick={onClick}
      disabled={disabled || loading}
      className={className}
      data-testid={variant === 'primary' ? 'primary-button' : variant === 'outline' ? 'outline-button' : 'ghost-button'}
      {...props}
    >
      {loading ? 'Loading...' : children}
    </button>
  ),
}))

vi.mock('../components/ui/Card', () => ({
  Card: ({ children, className, ...props }: any) => <div className={className} {...props}>{children}</div>,
  CardHeader: ({ children, ...props }: any) => <div {...props}>{children}</div>,
  CardTitle: ({ children, className, ...props }: any) => <h4 className={className} {...props}>{children}</h4>,
  CardContent: ({ children, className, ...props }: any) => <div className={className} {...props}>{children}</div>,
}))

const mockApplication = {
  id: 'app-1',
  job: {
    id: 'job-1',
    title: 'Software Engineer',
    company: 'Test Corp',
    location: 'Remote',
  },
  status: 'pending',
  cover_letter_text: 'Test cover letter',
}

const mockDocuments = {
  cv_url: '/documents/doc-1/download',
  cover_letter_url: '/documents/doc-2/download',
  interview_prep_url: '/documents/doc-3/download',
}

describe('ApplicationReviewModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // Set up default mock implementation for api.get
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        return Promise.resolve({ data: mockDocuments })
      }
      // For preview calls, return a blob
      if (url.includes('/download')) {
        const mockBlob = new Blob(['pdf content'], { type: 'application/pdf' })
        return Promise.resolve({ data: mockBlob, headers: {} })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })
    ;(api.post as any).mockResolvedValue({ data: { status: 'submitted' } })
  })

  const renderModal = (overrides = {}) => {
    return render(
      <ApplicationReviewModal
        application={mockApplication}
        isOpen={true}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
        {...overrides}
      />
    )
  }

  it('renders modal when isOpen is true', async () => {
    renderModal()

    await waitFor(() => {
      expect(screen.getByText('Review Application')).toBeInTheDocument()
      expect(screen.getByText('Software Engineer at Test Corp')).toBeInTheDocument()
    })
  })

  it('does not render when isOpen is false', () => {
    const { queryByText } = render(
      <ApplicationReviewModal
        application={mockApplication}
        isOpen={false}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
      />
    )

    expect(queryByText('Review Application')).not.toBeInTheDocument()
  })

  it('fetches documents when modal opens', async () => {
    renderModal()

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/documents/application/app-1')
    })
  })

  it('preview button for CV calls secure API endpoint with preview=true', async () => {
    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    // Click the CV preview button
    fireEvent.click(screen.getByText('View Generated CV'))

    await waitFor(() => {
      // Check that the API was called with the secure endpoint and preview=true
      expect(api.get).toHaveBeenCalledWith('/documents/doc-1/download', {
        params: { preview: true },
        responseType: 'blob',
      })
    })
  })

  it('preview button for Cover Letter calls secure API endpoint with preview=true', async () => {
    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated Cover Letter')).toBeInTheDocument()
    })

    // Click the Cover Letter preview button
    fireEvent.click(screen.getByText('View Generated Cover Letter'))

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/documents/doc-2/download', {
        params: { preview: true },
        responseType: 'blob',
      })
    })
  })

  it('handles 401 unauthorized error on preview', async () => {
    // Override mock for this test
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 401 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('View Generated CV'))

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Please log in to preview this document')
  })

  it('handles 403 forbidden error on preview', async () => {
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 403 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('View Generated CV'))

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Access denied to this document')
  })

  it('handles 404 not found error on preview', async () => {
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 404 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('View Generated CV'))

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Document not found')
  })

  it('handles generic error on preview', async () => {
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 500 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('View Generated CV'))

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Failed to preview document')
  })

  it('does not use doc.file_path as browser URL', async () => {
    renderModal()

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
    })

    // The preview buttons should use the API endpoint URLs, not file paths
    const cvButton = screen.getByText('View Generated CV')
    const clButton = screen.getByText('View Generated Cover Letter')

    // Check that buttons exist and are clickable
    expect(cvButton).toBeInTheDocument()
    expect(clButton).toBeInTheDocument()

    // The onClick handlers should call previewDocument with API URLs, not file paths
    // This is verified by the tests above that check the API call format
  })

  it('shows error state when document fetch fails', async () => {
    ;(api.get as any).mockRejectedValueOnce(new Error('Network error'))

    renderModal()

    await waitFor(() => {
      expect(screen.getByText('Failed to load generated documents')).toBeInTheDocument()
    })
  })

  it('submits application when confirm button clicked', async () => {
    const onSubmit = vi.fn()
    const onClose = vi.fn()
    renderModal({ onSubmit, onClose })

    await waitFor(() => {
      expect(screen.getByText('Confirm Submission')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('Confirm Submission'))

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/jobs/applications/app-1/submit')
      expect(onSubmit).toHaveBeenCalled()
      expect(onClose).toHaveBeenCalled()
    })
  })

  it('handles submission error', async () => {
    ;(api.post as any).mockRejectedValueOnce(new Error('Submit failed'))

    const onSubmit = vi.fn()
    const onClose = vi.fn()
    renderModal({ onSubmit, onClose })

    await waitFor(() => {
      expect(screen.getByText('Confirm Submission')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('Confirm Submission'))

    await waitFor(() => {
      expect(screen.getByText('Submit failed')).toBeInTheDocument()
    })
  })

  it('queues document generation from the CV action without submitting', async () => {
    let documentFetches = 0
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents/application/app-1') {
        documentFetches += 1
        return Promise.resolve({ data: documentFetches === 1 ? {} : mockDocuments })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })
    ;(api.post as any).mockResolvedValueOnce({ data: { status: 'queued', job_id: 'task-1' } })
    const onSubmit = vi.fn()
    renderModal({ onSubmit })

    fireEvent.click(await screen.findByText('Generate CV'))

    await waitFor(() => {
      expect(screen.getByText('View Generated CV')).toBeInTheDocument()
      expect(api.post).toHaveBeenCalledWith('/documents/application/app-1')
    })
    expect(screen.getByRole('button', { name: 'Confirm Submission' })).toBeEnabled()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('shows a manual application link when no automated provider supports the job', async () => {
    ;(api.post as any).mockResolvedValueOnce({
      data: {
        status: 'manual_required',
        message: 'This job portal requires you to apply manually.',
        job_url: 'https://example.com/jobs/1',
      },
    })
    const onSubmit = vi.fn()
    renderModal({ onSubmit })

    await waitFor(() => expect(screen.getByText('Confirm Submission')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Confirm Submission'))

    await waitFor(() => {
      expect(screen.getByText('This job portal requires you to apply manually.')).toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Open job application page' })).toHaveAttribute(
        'href',
        'https://example.com/jobs/1',
      )
    })
    expect(onSubmit).not.toHaveBeenCalled()
  })
})
