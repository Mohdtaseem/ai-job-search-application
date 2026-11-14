import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { BrowserRouter } from 'react-router-dom'
import { JobSourcesPage } from '../pages/JobSourcesPage'
import { jobSourcesApi } from '../lib/api'

// Mock the API
vi.mock('../lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
  jobSourcesApi: {
    list: vi.fn().mockResolvedValue({ data: [] }),
    get: vi.fn().mockResolvedValue({ data: null }),
    create: vi.fn().mockResolvedValue({ data: null }),
    update: vi.fn().mockResolvedValue({ data: null }),
    delete: vi.fn().mockResolvedValue({}),
    discover: vi.fn().mockResolvedValue({ data: { status: 'completed', jobs_discovered: 0, jobs_saved: 0 } }),
    discoverAll: vi.fn().mockResolvedValue({ data: { status: 'completed', jobs_discovered: 0, jobs_saved: 0 } }),
    discoverAllBackground: vi.fn().mockResolvedValue({ data: { status: 'queued', job_id: 'job-123' } }),
  },
  pollTaskStatus: vi.fn(),
}))

// Mock react-hot-toast - render toasts in the document for testing
vi.mock('react-hot-toast', () => {
  const Toaster = ({ children }: any) => <div data-testid="toaster">{children}</div>
  return {
    toast: {
      success: vi.fn((msg) => {
        const el = document.createElement('div')
        el.setAttribute('role', 'alert')
        el.textContent = msg
        document.body.appendChild(el)
        return { dismiss: vi.fn(() => el.remove()) }
      }),
      error: vi.fn((msg) => {
        const el = document.createElement('div')
        el.setAttribute('role', 'alert')
        el.textContent = msg
        document.body.appendChild(el)
        return { dismiss: vi.fn(() => el.remove()) }
      }),
      loading: vi.fn(),
      dismiss: vi.fn(),
    },
    Toaster,
  }
})

// Mock lucide-react with proper accessibility
vi.mock('lucide-react', () => ({
  Plus: () => <svg data-testid="plus-icon" aria-hidden="true" />,
  Trash2: () => <svg data-testid="trash-icon" aria-hidden="true" />,
  Edit: () => <svg data-testid="edit-icon" aria-hidden="true" />,
  Play: () => <svg data-testid="play-icon" aria-hidden="true" />,
  Loader2: () => <svg data-testid="loader-icon" aria-hidden="true" />,
  ExternalLink: () => <svg data-testid="external-link-icon" aria-hidden="true" />,
  Search: () => <svg data-testid="search-icon" aria-hidden="true" />,
  Rss: () => <svg data-testid="rss-icon" aria-hidden="true" />,
  Database: () => <svg data-testid="database-icon" aria-hidden="true" />,
  AlertCircle: () => <svg data-testid="alert-icon" aria-hidden="true" />,
  CheckCircle: () => <svg data-testid="check-icon" aria-hidden="true" />,
  X: () => <svg data-testid="x-icon" aria-hidden="true" />,
}))

// Mock UI components with proper accessibility and behavior
vi.mock('../components/ui/Button', () => {
  const { forwardRef, Children, isValidElement } = require('react')
  return {
    Button: forwardRef<HTMLButtonElement, any>(
      ({ children, onClick, disabled, loading, variant, size, className, type, 'aria-label': ariaLabel, ...props }, ref) => {
        // Check if button has visible text content (not just icons)
        // Icons are SVG elements with aria-hidden="true"
        let hasVisibleText = false
        Children.forEach(children, (child) => {
          if (typeof child === 'string' && child.trim().length > 0) {
            hasVisibleText = true
          } else if (isValidElement(child)) {
            // Check if it's an icon (svg with aria-hidden) or has text content
            if (child.type === 'svg' && child.props?.['aria-hidden'] === 'true') {
              // This is an icon, not visible text
            } else if (typeof child.props?.children === 'string' && child.props.children.trim().length > 0) {
              hasVisibleText = true
            }
          }
        })

        // Only set aria-label if explicitly provided OR if button has no visible text (icon-only)
        const buttonAriaLabel = ariaLabel || (hasVisibleText ? undefined : 'button')

        return (
          <button
            ref={ref}
            onClick={onClick}
            disabled={disabled || loading}
            className={className}
            type={type}
            aria-label={buttonAriaLabel}
            aria-busy={loading}
            data-testid={variant === 'primary' ? 'primary-button' : variant === 'outline' ? 'outline-button' : variant === 'ghost' ? 'ghost-button' : variant === 'danger' ? 'danger-button' : 'button'}
            {...props}
          >
            {loading ? <span data-testid="spinner">Loading...</span> : children}
          </button>
        )
      },
    ),
  }
})

vi.mock('../components/ui/Input', () => {
  const { forwardRef } = require('react')
  return {
    Input: forwardRef<HTMLInputElement, any>(
      ({ label, error, className, id, helperText, ...props }, ref) => {
        const inputId = id || props.name || label?.toLowerCase().replace(/\s+/g, '-') || 'input'
        return (
          <div className={className}>
            {label && (
              <label htmlFor={inputId} className="block text-sm font-medium text-gray-700 mb-1">
                {label}
              </label>
            )}
            <input
              ref={ref}
              id={inputId}
              className="w-full px-3 py-2 border rounded-lg shadow-sm placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed"
              aria-invalid={error ? 'true' : 'false'}
              aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
              {...props}
            />
            {error && (
              <p id={`${inputId}-error`} className="mt-1 text-sm text-red-600" role="alert">
                {error}
              </p>
            )}
            {helperText && !error && (
              <p id={`${inputId}-helper`} className="mt-1 text-sm text-gray-500">
                {helperText}
              </p>
            )}
          </div>
        )
      },
    ),
  }
})

vi.mock('../components/ui/Select', () => {
  const { forwardRef } = require('react')
  return {
    Select: forwardRef<HTMLSelectElement, any>(
      ({ label, value, onValueChange, onChange, error, className, children, id, ...props }, ref) => {
        const selectId = id || props.name || label?.toLowerCase().replace(/\s+/g, '-') || 'select'
        const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
          onValueChange?.(e.target.value)
          onChange?.(e.target.value)
        }
        return (
          <div className={className}>
            {label && (
              <label htmlFor={selectId} className="block text-sm font-medium text-gray-700 mb-1">
                {label}
              </label>
            )}
            <select
              ref={ref}
              id={selectId}
              value={value}
              onChange={handleChange}
              className="w-full px-3 py-2 border rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed"
              aria-invalid={error ? 'true' : 'false'}
              {...props}
            >
              {children}
            </select>
            {error && (
              <p className="mt-1 text-sm text-red-600" role="alert">
                {error}
              </p>
            )}
          </div>
        )
      },
    ),
  }
})

vi.mock('../components/ui/Card', () => {
  const { forwardRef } = require('react')
  return {
    Card: forwardRef<HTMLDivElement, any>(({ children, className, ...props }, ref) => (
      <div ref={ref} className={className} {...props}>{children}</div>
    )),
    CardHeader: forwardRef<HTMLDivElement, any>(({ children, className, ...props }, ref) => (
      <div ref={ref} className={className} {...props}>{children}</div>
    )),
    CardTitle: ({ children, className, ...props }: any) => <h3 className={className} {...props}>{children}</h3>,
    CardDescription: ({ children, className, ...props }: any) => <p className={className} {...props}>{children}</p>,
    CardContent: forwardRef<HTMLDivElement, any>(({ children, className, ...props }, ref) => (
      <div ref={ref} className={className} {...props}>{children}</div>
    )),
    CardFooter: forwardRef<HTMLDivElement, any>(({ children, className, ...props }, ref) => (
      <div ref={ref} className={className} {...props}>{children}</div>
    )),
  }
})

const mockSources = [
  {
    id: 'source-1',
    user_id: 'user-1',
    name: 'RemoteOK RSS',
    source_type: 'rss',
    url: 'https://remoteok.io/feed',
    headers: {},
    params: {},
    search_query: null,
    max_results: 20,
    is_active: true,
    last_checked: '2024-01-15T10:00:00Z',
    created_at: '2024-01-01T10:00:00Z',
    updated_at: '2024-01-01T10:00:00Z',
  },
  {
    id: 'source-2',
    user_id: 'user-1',
    name: 'LinkedIn Search',
    source_type: 'search',
    url: 'https://serpapi.com/search',
    headers: {},
    params: { location: 'Remote' },
    search_query: 'software engineer python remote',
    max_results: 10,
    is_active: true,
    last_checked: '2024-01-14T10:00:00Z',
    created_at: '2024-01-02T10:00:00Z',
    updated_at: '2024-01-02T10:00:00Z',
  },
  {
    id: 'source-3',
    user_id: 'user-1',
    name: 'Inactive API',
    source_type: 'api',
    url: 'https://api.example.com/jobs',
    headers: { Authorization: 'Bearer token' },
    params: {},
    search_query: null,
    max_results: 15,
    is_active: false,
    last_checked: null,
    created_at: '2024-01-03T10:00:00Z',
    updated_at: '2024-01-03T10:00:00Z',
  },
]

const renderJobSourcesPage = () => {
  return render(
    <BrowserRouter>
      <JobSourcesPage />
    </BrowserRouter>
  )
}

// Helper to get the card header element (contains both source info and action buttons) for a specific source by name
const getSourceCardHeader = (name: string) => {
  const heading = screen.getByText(name)
  // The heading is in a flex container (left side), its parent is the justify-between div
  // which contains both the left side (name, URL) and right side (status, buttons)
  const cardHeader = heading.closest('[class*="justify-between"]')
  if (!cardHeader) {
    throw new Error(`Could not find card header for source: ${name}`)
  }
  return cardHeader
}

describe('JobSourcesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    ;(jobSourcesApi.list as any).mockResolvedValue({ data: mockSources })
    // Clean up any toast elements
    document.body.querySelectorAll('[role="alert"]').forEach(el => el.remove())
  })

  it('renders job sources list', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
      expect(screen.getByText('LinkedIn Search')).toBeInTheDocument()
      expect(screen.getByText('Inactive API')).toBeInTheDocument()
    })
  })

  it('shows source type badges', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('RSS Feed')).toBeInTheDocument()
      expect(screen.getByText('Search Query')).toBeInTheDocument()
      expect(screen.getByText('API Endpoint')).toBeInTheDocument()
    })
  })

  it('shows status badges', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      // Active sources should show Active status (two sources are active)
      const activeBadges = screen.getAllByText('Active')
      expect(activeBadges.length).toBeGreaterThanOrEqual(2)
      // Inactive source should show Inactive (appears in badge and status field)
      const inactiveTexts = screen.getAllByText('Inactive')
      expect(inactiveTexts.length).toBeGreaterThanOrEqual(1)
    })
  })

  it('create search source opens modal', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    // Click Add Source button
    const addButton = screen.getByRole('button', { name: /add source/i })
    fireEvent.click(addButton)

    await waitFor(() => {
      expect(screen.getByText('Add Job Source')).toBeInTheDocument()
    })

    // Fill form for search source
    const nameInput = screen.getByLabelText('Name')
    fireEvent.change(nameInput, { target: { value: 'Test Search' } })

    const urlInput = screen.getByLabelText('URL')
    fireEvent.change(urlInput, { target: { value: 'https://serpapi.com/search' } })

    // Select search type
    const typeSelect = screen.getByLabelText('Source Type')
    fireEvent.change(typeSelect, { target: { value: 'search' } })

    // Wait for search query field to appear (form should re-render)
    await waitFor(() => {
      const searchQueryInput = screen.getByLabelText('Search Query')
      fireEvent.change(searchQueryInput, { target: { value: 'python developer remote' } })
    })

    // Submit form
    const createButton = screen.getByRole('button', { name: /create/i })
    ;(jobSourcesApi.create as any).mockResolvedValue({ data: { ...mockSources[0], id: 'new-source' } })

    fireEvent.click(createButton)

    await waitFor(() => {
      expect(jobSourcesApi.create).toHaveBeenCalledWith(
        expect.objectContaining({
          name: 'Test Search',
          source_type: 'search',
          url: 'https://serpapi.com/search',
          search_query: 'python developer remote',
        })
      )
    })
  })

  it('edit source shows form with existing values', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
    })

    // Find the card for the first source and click its edit button
    const firstCard = getSourceCardHeader('RemoteOK RSS')
    const cardScope = within(firstCard)

    // In the card actions: Discover (outline, has text), Edit (outline, icon-only), Delete (ghost, icon-only)
    const outlineButtons = cardScope.getAllByTestId('outline-button')
    // First outline button with text is Discover, second (icon-only) is Edit
    expect(outlineButtons.length).toBeGreaterThanOrEqual(2)
    fireEvent.click(outlineButtons[1]) // Edit button

    await waitFor(() => {
      expect(screen.getByText('Edit Source')).toBeInTheDocument()
      expect(screen.getByDisplayValue('RemoteOK RSS')).toBeInTheDocument()
      expect(screen.getByDisplayValue('https://remoteok.io/feed')).toBeInTheDocument()
    })
  })

  it('trigger discovery calls API and shows success', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
    })

    // Mock discover response
    ;(jobSourcesApi.discover as any).mockResolvedValue({
      data: {
        status: 'completed',
        jobs_discovered: 5,
        jobs_saved: 3,
      }
    })

    // Find the card for the first source and click its discover button
    const firstCard = getSourceCardHeader('RemoteOK RSS')
    const cardScope = within(firstCard)

    const outlineButtons = cardScope.getAllByTestId('outline-button')
    // First outline button is Discover (has text "Discover")
    expect(outlineButtons.length).toBeGreaterThan(0)
    fireEvent.click(outlineButtons[0])

    await waitFor(() => {
      expect(jobSourcesApi.discover).toHaveBeenCalledWith('source-1')
    })

    await waitFor(() => {
      expect(screen.getByText(/discovered 5 jobs, saved 3/i)).toBeInTheDocument()
    })
  })

  it('handles discovery error', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
    })

    // Mock discover error
    ;(jobSourcesApi.discover as any).mockRejectedValue(new Error('SerpAPI key not configured'))

    const firstCard = getSourceCardHeader('RemoteOK RSS')
    const cardScope = within(firstCard)

    const outlineButtons = cardScope.getAllByTestId('outline-button')
    fireEvent.click(outlineButtons[0])

    await waitFor(() => {
      expect(screen.getByText(/serpapi key not configured/i)).toBeInTheDocument()
    })
  })

  it('delete source confirms and calls API', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
    })

    ;(jobSourcesApi.delete as any).mockResolvedValue({})

    // Mock window.confirm to return true
    vi.spyOn(window, 'confirm').mockReturnValue(true)

    // Find the card for the first source and click its delete button
    const firstCard = getSourceCardHeader('RemoteOK RSS')
    const cardScope = within(firstCard)

    // Delete button is a ghost button (icon-only)
    const ghostButtons = cardScope.getAllByTestId('ghost-button')
    expect(ghostButtons.length).toBeGreaterThan(0)
    fireEvent.click(ghostButtons[0])

    await waitFor(() => {
      expect(jobSourcesApi.delete).toHaveBeenCalledWith('source-1')
    })
  })

  it('shows search query for search sources', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Search Query:')).toBeInTheDocument()
      expect(screen.getByText('software engineer python remote')).toBeInTheDocument()
    })
  })

  it('shows headers and params for API sources', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      // Find the Inactive API card and check for headers
      expect(screen.getByText('Headers:')).toBeInTheDocument()
      expect(screen.getByText('Authorization: Bearer token')).toBeInTheDocument()
    })
  })

  it('discover all button calls API', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    ;(jobSourcesApi.discoverAll as any).mockResolvedValue({
      data: { status: 'completed', jobs_discovered: 10, jobs_saved: 5 }
    })

    const discoverAllButton = screen.getByRole('button', { name: /discover all/i })
    fireEvent.click(discoverAllButton)

    await waitFor(() => {
      expect(jobSourcesApi.discoverAll).toHaveBeenCalled()
    })
  })

  it('background discovery button calls API', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    ;(jobSourcesApi.discoverAllBackground as any).mockResolvedValue({
      data: { status: 'queued', job_id: 'job-123' }
    })

    const backgroundButton = screen.getByRole('button', { name: /background/i })
    fireEvent.click(backgroundButton)

    await waitFor(() => {
      expect(jobSourcesApi.discoverAllBackground).toHaveBeenCalled()
    })
  })

  it('handles loading state', async () => {
    let resolvePromise: (value: any) => void
    const promise = new Promise((resolve) => {
      resolvePromise = resolve
    })
    ;(jobSourcesApi.list as any).mockReturnValue(promise)

    renderJobSourcesPage()

    // The loading state uses the page's dedicated CSS spinner class.
    const spinner = document.querySelector('.loading-spinner')
    expect(spinner).toBeInTheDocument()

    // Resolve the promise
    resolvePromise!({ data: mockSources })

    await waitFor(() => {
      expect(screen.getByText('RemoteOK RSS')).toBeInTheDocument()
    })
  })

  it('shows empty state when no sources', async () => {
    ;(jobSourcesApi.list as any).mockResolvedValue({ data: [] })

    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('No job sources configured')).toBeInTheDocument()
      expect(screen.getByText('Add a job source to start automated job discovery')).toBeInTheDocument()
    })
  })

  it('create source validates required fields', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    const addButton = screen.getByRole('button', { name: /add source/i })
    fireEvent.click(addButton)

    await waitFor(() => {
      expect(screen.getByText('Add Job Source')).toBeInTheDocument()
    })

    // Try to submit without filling required fields
    const createButton = screen.getByRole('button', { name: /create/i })
    fireEvent.click(createButton)

    await waitFor(() => {
      expect(screen.getByText('Name is required')).toBeInTheDocument()
      expect(screen.getByText('Invalid URL')).toBeInTheDocument()
    })
  })

  it('create search source validates search query required', async () => {
    renderJobSourcesPage()

    await waitFor(() => {
      expect(screen.getByText('Job Sources')).toBeInTheDocument()
    })

    const addButton = screen.getByRole('button', { name: /add source/i })
    fireEvent.click(addButton)

    await waitFor(() => {
      expect(screen.getByText('Add Job Source')).toBeInTheDocument()
    })

    // Fill name and URL, select search type but no search query
    const nameInput = screen.getByLabelText('Name')
    fireEvent.change(nameInput, { target: { value: 'Test Search' } })

    const urlInput = screen.getByLabelText('URL')
    fireEvent.change(urlInput, { target: { value: 'https://serpapi.com/search' } })

    const typeSelect = screen.getByLabelText('Source Type')
    fireEvent.change(typeSelect, { target: { value: 'search' } })

    // Submit without search query
    const createButton = screen.getByRole('button', { name: /create/i })
    fireEvent.click(createButton)

    await waitFor(() => {
      expect(screen.getByText('Search query is required for search sources')).toBeInTheDocument()
    })
  })
})
