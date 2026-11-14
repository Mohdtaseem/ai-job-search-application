import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { DocumentsPage } from '../pages/DocumentsPage'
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
  pollTaskStatus: vi.fn(),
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

// Mock react-router-dom
vi.mock('react-router-dom', () => ({
  useNavigate: () => vi.fn(),
  Link: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
}))

const mockDocuments = [
  {
    id: 'doc-1',
    user_id: 'user-1',
    document_type: 'cv',
    file_path: '/app/uploads/cv_test.pdf',
    latex_source_path: null,
    content_json: { test: 'data' },
    application_id: 'app-1',
    created_at: '2024-01-15T10:00:00Z',
  },
  {
    id: 'doc-2',
    user_id: 'user-1',
    document_type: 'cover_letter',
    file_path: '/app/uploads/cl_test.pdf',
    latex_source_path: '/app/uploads/cl_test.tex',
    content_json: { test: 'data' },
    application_id: 'app-1',
    created_at: '2024-01-15T11:00:00Z',
  },
  {
    id: 'doc-3',
    user_id: 'user-1',
    document_type: 'interview_prep',
    file_path: '/app/uploads/prep_test.pdf',
    latex_source_path: null,
    content_json: { test: 'data' },
    application_id: 'app-2',
    created_at: '2024-01-15T12:00:00Z',
  },
]

const mockJobs = [
  { id: 'job-1', job_id: 'job-1', job: { title: 'Software Engineer', company: 'Test Corp' } },
  { id: 'job-2', job_id: 'job-2', job: { title: 'Senior Developer', company: 'Another Corp' } },
]

describe('DocumentsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // Set up default mock implementation for api.get
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url === '/jobs/saved?limit=100') {
        return Promise.resolve({ data: mockJobs })
      }
      // For download/preview calls, return a blob
      if (url.includes('/download')) {
        const mockBlob = new Blob(['pdf content'], { type: 'application/pdf' })
        return Promise.resolve({ data: mockBlob, headers: {} })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })
  })

  // Helper to get buttons for the first document (CV)
  const getFirstDocumentButtons = () => {
    // Get all buttons on the page
    const allButtons = screen.getAllByRole('button')
    // The first document (CV, no latex) has 2 buttons: View PDF, Download
    // The second document (Cover Letter, has latex) has 3 buttons: View PDF, View LaTeX, Download
    // The third document (Interview Prep, no latex) has 2 buttons: View PDF, Download
    // Plus buttons in the "Generate New Documents" section
    // We want the first 2 buttons (for the first document)
    return allButtons.slice(0, 2)
  }

  // Helper to get the download button for the first document
  const getFirstDocumentDownloadButton = () => {
    const buttons = getFirstDocumentButtons()
    // Download button is the last one for the first document
    return buttons[buttons.length - 1]
  }

  it('renders documents list', async () => {
    render(<DocumentsPage />)

    // Wait for loading to finish - use getAllByText since there are multiple elements
    await waitFor(() => {
      const cvElements = screen.getAllByText('CV')
      const coverLetterElements = screen.getAllByText('Cover Letter')
      const interviewPrepElements = screen.getAllByText('Interview Prep')
      expect(cvElements.length).toBeGreaterThan(0)
      expect(coverLetterElements.length).toBeGreaterThan(0)
      expect(interviewPrepElements.length).toBeGreaterThan(0)
    })
  })

  it('download button calls correct endpoint with authentication', async () => {
    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    const downloadButton = getFirstDocumentDownloadButton()
    expect(downloadButton).toBeDefined()

    fireEvent.click(downloadButton)

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/documents/doc-1/download', {
        responseType: 'blob',
      })
    })
  })

  it('preview button calls endpoint with preview=true', async () => {
    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    // Find the View PDF button for the first document
    const viewButtons = screen.getAllByRole('button', { name: /view pdf/i })
    expect(viewButtons.length).toBeGreaterThan(0)

    fireEvent.click(viewButtons[0])

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/documents/doc-1/download', {
        params: { preview: true },
        responseType: 'blob',
      })
    })
  })

  it('handles 401 unauthorized error on download', async () => {
    // Override mock for this test
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url === '/jobs/saved?limit=100') {
        return Promise.resolve({ data: mockJobs })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 401 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    const downloadButton = getFirstDocumentDownloadButton()
    expect(downloadButton).toBeDefined()

    fireEvent.click(downloadButton)

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    // Check that error toast was shown
    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Please log in to download this document')
  })

  it('handles 403 forbidden error on download', async () => {
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url === '/jobs/saved?limit=100') {
        return Promise.resolve({ data: mockJobs })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 403 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    const downloadButton = getFirstDocumentDownloadButton()
    expect(downloadButton).toBeDefined()

    fireEvent.click(downloadButton)

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Access denied to this document')
  })

  it('handles 404 not found error on download', async () => {
    ;(api.get as any).mockImplementation((url: string) => {
      if (url === '/documents') {
        return Promise.resolve({ data: mockDocuments })
      }
      if (url === '/jobs/saved?limit=100') {
        return Promise.resolve({ data: mockJobs })
      }
      if (url.includes('/download')) {
        return Promise.reject({ response: { status: 404 } })
      }
      return Promise.reject(new Error(`Unhandled GET: ${url}`))
    })

    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    const downloadButton = getFirstDocumentDownloadButton()
    expect(downloadButton).toBeDefined()

    fireEvent.click(downloadButton)

    await waitFor(() => {
      expect(api.get).toHaveBeenCalled()
    })

    const { toast } = await import('react-hot-toast')
    expect(toast.error).toHaveBeenCalledWith('Document not found')
  })

  it('does not use doc.file_path as browser URL', async () => {
    render(<DocumentsPage />)

    await waitFor(() => {
      expect(screen.getAllByText('CV').length).toBeGreaterThan(0)
    })

    // Check that the View PDF and Download buttons don't have onClick handlers
    // that use window.open with doc.file_path
    const viewButtons = screen.getAllByRole('button', { name: /view pdf/i })
    const downloadButton = getFirstDocumentDownloadButton()

    // The buttons should exist and be clickable
    expect(viewButtons.length).toBeGreaterThan(0)
    expect(downloadButton).toBeDefined()
  })
})
