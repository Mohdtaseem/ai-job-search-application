import { render, screen, fireEvent, waitFor, within, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { CompanyResearchPanel } from './CompanyResearchPanel'
import { enhancedApplicationsApi } from '../../lib/api'

// Mock the API
vi.mock('../../lib/api', () => ({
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
  enhancedApplicationsApi: {
    getResearch: vi.fn(),
    createResearch: vi.fn(),
    updateResearch: vi.fn(),
  },
  pollTaskStatus: vi.fn(),
}))

// Helper to wait for loading to complete
const waitForLoading = async () => {
  await waitFor(() => {
    expect(screen.queryByTestId('loader-icon')).not.toBeInTheDocument()
  }, { timeout: 5000 })
}

// Mock react-hot-toast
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

// Mock lucide-react
vi.mock('lucide-react', () => ({
  Building2: () => <svg data-testid="building-icon" aria-hidden="true" />,
  Search: () => <svg data-testid="search-icon" aria-hidden="true" />,
  Target: () => <svg data-testid="target-icon" aria-hidden="true" />,
  Users: () => <svg data-testid="users-icon" aria-hidden="true" />,
  TrendingUp: () => <svg data-testid="trending-icon" aria-hidden="true" />,
  Plus: () => <svg data-testid="plus-icon" aria-hidden="true" />,
  Trash2: () => <svg data-testid="trash-icon" aria-hidden="true" />,
  Edit2: () => <svg data-testid="edit-icon" aria-hidden="true" />,
  Sparkles: () => <svg data-testid="sparkles-icon" aria-hidden="true" />,
  Loader2: () => <svg data-testid="loader-icon" aria-hidden="true" />,
  ExternalLink: () => <svg data-testid="external-link-icon" aria-hidden="true" />,
  Award: () => <svg data-testid="award-icon" aria-hidden="true" />,
  Globe: () => <svg data-testid="globe-icon" aria-hidden="true" />,
  Briefcase: () => <svg data-testid="briefcase-icon" aria-hidden="true" />,
  DollarSign: () => <svg data-testid="dollar-icon" aria-hidden="true" />,
  Star: () => <svg data-testid="star-icon" aria-hidden="true" />,
  BookOpen: () => <svg data-testid="book-icon" aria-hidden="true" />,
  Zap: () => <svg data-testid="zap-icon" aria-hidden="true" />,
  Shield: () => <svg data-testid="shield-icon" aria-hidden="true" />,
  RefreshCw: () => <svg data-testid="refresh-icon" aria-hidden="true" />,
  X: () => <svg data-testid="x-icon" aria-hidden="true" />,
  Check: () => <svg data-testid="check-icon" aria-hidden="true" />,
  Linkedin: () => <svg data-testid="linkedin-icon" aria-hidden="true" />,
  Twitter: () => <svg data-testid="twitter-icon" aria-hidden="true" />,
  Github: () => <svg data-testid="github-icon" aria-hidden="true" />,
  Lightbulb: () => <svg data-testid="lightbulb-icon" aria-hidden="true" />,
  MessageSquare: () => <svg data-testid="message-square-icon" aria-hidden="true" />,
  AlertTriangle: () => <svg data-testid="alert-triangle-icon" aria-hidden="true" />,
  Save: () => <svg data-testid="save-icon" aria-hidden="true" />,
}))

// Mock UI components
vi.mock('../ui/Button', () => {
  const { forwardRef, Children, isValidElement } = require('react')
  return {
    Button: forwardRef<HTMLButtonElement, any>(
      ({ children, onClick, disabled, loading, variant, size, className, type, 'aria-label': ariaLabel, ...props }, ref) => {
        let hasVisibleText = false
        Children.forEach(children, (child) => {
          if (typeof child === 'string' && child.trim().length > 0) {
            hasVisibleText = true
          } else if (isValidElement(child)) {
            if (child.type === 'svg' && child.props?.['aria-hidden'] === 'true') {
            } else if (typeof child.props?.children === 'string' && child.props.children.trim().length > 0) {
              hasVisibleText = true
            }
          }
        })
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

vi.mock('../ui/Input', () => {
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

vi.mock('../ui/Textarea', () => {
  const { forwardRef } = require('react')
  return {
    Textarea: forwardRef<HTMLTextAreaElement, any>(
      ({ label, error, className, id, helperText, ...props }, ref) => {
        const textareaId = id || props.name || label?.toLowerCase().replace(/\s+/g, '-') || 'textarea'
        return (
          <div className={className}>
            {label && (
              <label htmlFor={textareaId} className="block text-sm font-medium text-gray-700 mb-1">
                {label}
              </label>
            )}
            <textarea
              ref={ref}
              id={textareaId}
              className="w-full px-3 py-2 border rounded-lg shadow-sm placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed"
              aria-invalid={error ? 'true' : 'false'}
              aria-describedby={error ? `${textareaId}-error` : helperText ? `${textareaId}-helper` : undefined}
              {...props}
            />
            {error && (
              <p id={`${textareaId}-error`} className="mt-1 text-sm text-red-600" role="alert">
                {error}
              </p>
            )}
            {helperText && !error && (
              <p id={`${textareaId}-helper`} className="mt-1 text-sm text-gray-500">
                {helperText}
              </p>
            )}
          </div>
        )
      },
    ),
  }
})

vi.mock('../ui/Select', () => {
  const { forwardRef, createContext, useContext, useState, useRef } = require('react')

  // Create a context for the compound select components (matching the real implementation)
  const CompoundSelectContext = createContext<any>(null)

  function useCompoundSelectContext() {
    const context = useContext(CompoundSelectContext)
    if (!context) {
      throw new Error('Compound Select components must be used within Select')
    }
    return context
  }

  const SelectRoot = forwardRef<any, any>(({ children, value, onValueChange, defaultValue, disabled, className, ...props }, ref) => {
    const [open, setOpen] = useState(false)
    const triggerRef = useRef<HTMLButtonElement>(null)
    const contextValue = { value, onValueChange, disabled, open, setOpen, triggerRef, placeholder: defaultValue }
    return (
      <CompoundSelectContext.Provider value={contextValue}>
        <div className={className} ref={ref} {...props}>
          {children}
        </div>
      </CompoundSelectContext.Provider>
    )
  })

  const SelectTrigger = forwardRef<HTMLButtonElement, any>(({ children, className, ...props }, ref) => {
    const context = useCompoundSelectContext()
    return (
      <button
        ref={ref}
        type="button"
        className={`w-full px-3 py-2 border rounded-lg shadow-sm appearance-none flex items-center justify-between focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:bg-gray-50 disabled:text-gray-500 disabled:cursor-not-allowed ${context.disabled ? 'bg-gray-50' : 'bg-white'} ${className || ''}`}
        onClick={() => context.setOpen?.(!context.open)}
        aria-haspopup="listbox"
        aria-expanded={context.open}
        disabled={context.disabled}
        {...props}
      >
        {children || context.placeholder || context.value || 'Select...'}
      </button>
    )
  })

  const SelectContent = ({ children, className }: any) => {
    const context = useCompoundSelectContext()
    if (!context.open) return null
    return (
      <div className={`absolute z-50 w-full mt-1 ${className || ''}`}>
        <div className="bg-white border rounded-lg shadow-lg max-h-60 overflow-auto">
          {children}
        </div>
      </div>
    )
  }

  const SelectItem = ({ children, value, disabled, className }: any) => {
    const context = useCompoundSelectContext()
    const isSelected = context.value === value
    return (
      <button
        type="button"
        role="option"
        aria-selected={isSelected}
        disabled={disabled}
        className={`w-full px-3 py-2 text-left hover:bg-gray-100 focus:bg-gray-100 focus:outline-none focus:ring-1 focus:ring-primary-500 ${disabled ? 'text-gray-400 cursor-not-allowed' : ''} ${isSelected ? 'bg-primary-50 text-primary-700' : ''} ${className || ''}`}
        onClick={() => !disabled && context.onValueChange?.(value)}
      >
        {children}
      </button>
    )
  }

  const SelectValue = ({ placeholder }: any) => <span>{placeholder}</span>

  return {
    Select: SelectRoot,
    SelectTrigger,
    SelectContent,
    SelectItem,
    SelectValue,
    NativeSelect: SelectRoot,
  }
})

vi.mock('../ui/Tabs', () => {
  const { Children } = require('react')
  return {
    Tabs: ({ children, value, onValueChange, defaultValue, className }: any) => {
      const activeValue = value !== undefined ? value : defaultValue
      return (
        <div className={className} data-testid="tabs">
          {Children.map(children, (child: any) => {
            if (child.type.name === 'TabsList') {
              // Clone the TabsList children to pass onClick to each TabsTrigger
              return Children.map(child.props.children, (triggerChild: any) => {
                if (triggerChild.type.name === 'TabsTrigger') {
                  return {
                    ...triggerChild,
                    props: {
                      ...triggerChild.props,
                      onClick: () => onValueChange?.(triggerChild.props.value),
                      'aria-selected': triggerChild.props.value === activeValue,
                    },
                  }
                }
                return triggerChild
              })
            }
            if (child.type.name === 'TabsContent') {
              if (child.props.value === activeValue) {
                return child
              }
              return null
            }
            return child
          })}
        </div>
      )
    },
    TabsList: ({ children, className }: any) => <div className={className} role="tablist">{children}</div>,
    TabsTrigger: ({ children, value, className, disabled, onClick, 'aria-selected': ariaSelected }: any) => (
      <button
        role="tab"
        aria-selected={ariaSelected}
        className={className}
        disabled={disabled}
        data-testid={`tab-${value}`}
        onClick={onClick}
      >
        {children}
      </button>
    ),
    TabsContent: ({ children, value, className }: any) => <div className={className} role="tabpanel">{children}</div>,
  }
})

vi.mock('../ui/Card', () => {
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

vi.mock('../ui/Dialog', () => ({
  Dialog: ({ open, children }: any) => open ? <div data-testid="dialog">{children}</div> : null,
  DialogTrigger: ({ children }: any) => <div>{children}</div>,
  DialogContent: ({ children, className, onOpenChange }: any) => (
    <div className={className} data-testid="dialog-content" onClick={onOpenChange}>
      {children}
    </div>
  ),
  DialogHeader: ({ children, className }: any) => <div className={className}>{children}</div>,
  DialogTitle: ({ children, className }: any) => <h2 className={className}>{children}</h2>,
  DialogDescription: ({ children, className }: any) => <p className={className}>{children}</p>,
  DialogFooter: ({ children, className }: any) => <div className={className}>{children}</div>,
}))

vi.mock('../ui/Badge', () => ({
  Badge: ({ children, variant, className }: any) => (
    <span className={className} data-testid={`badge-${variant}`}>{children}</span>
  ),
}))

vi.mock('../ui/Label', () => ({
  Label: ({ children, htmlFor, className }: any) => (
    <label htmlFor={htmlFor} className={className}>{children}</label>
  ),
}))

vi.mock('../ui/Separator', () => ({
  Separator: ({ className, ...props }: any) => <hr className={className} {...props} />,
}))

vi.mock('../ui/DropdownMenu', () => ({
  DropdownMenu: ({ children }: any) => <div>{children}</div>,
  DropdownMenuTrigger: ({ children }: any) => <div>{children}</div>,
  DropdownMenuContent: ({ children, className, align }: any) => (
    <div className={className} data-testid="dropdown-menu-content" data-align={align}>
      {children}
    </div>
  ),
  DropdownMenuItem: ({ children, onClick, className, ...props }: any) => (
    <button onClick={onClick} className={className} {...props}>
      {children}
    </button>
  ),
  DropdownMenuSeparator: ({ className }: any) => <hr className={className} />,
}))

const mockResearch = {
  id: 'research-1',
  application_id: 'app-1',
  company_name: 'Test Corp',
  company_website: 'https://testcorp.com',
  company_size: '501-1000',
  company_industry: 'Technology',
  company_description: 'A leading technology company',
  company_mission: 'To innovate',
  company_values: ['Innovation', 'Excellence'],
  company_culture_notes: 'Great culture',
  company_tech_stack: ['React', 'Node.js', 'AWS'],
  // Company competitors are stored as strings in the form data
  company_competitors: ['Competitor 1', 'Competitor 2'],
  company_news: ['Recent funding round'],
  company_social_links: { linkedin: 'https://linkedin.com/company/testcorp' },
  research_links: [],
  interview_resources: [],
  salary_data: undefined,
  ai_summary: '',
  ai_key_insights: [],
  ai_interview_tips: [],
  ai_questions_to_ask: [],
  ai_red_flags: [],
  created_at: '2024-01-01T10:00:00Z',
  updated_at: '2024-01-01T10:00:00Z',
}

const renderCompanyResearchPanel = (overrides = {}) => {
  return render(
    <CompanyResearchPanel
      applicationId="app-1"
      jobTitle="Software Engineer"
      companyName="Test Corp"
      {...overrides}
    />
  )
}

describe('CompanyResearchPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    ;(enhancedApplicationsApi.getResearch as any).mockResolvedValue({ data: mockResearch })
    document.body.querySelectorAll('[role="alert"]').forEach(el => el.remove())
  })

  it('renders company research panel with tabs', async () => {
    renderCompanyResearchPanel()

    await waitForLoading()

    expect(screen.getByText('Company Research')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Overview')).toBeInTheDocument()
      expect(screen.getByText('Details')).toBeInTheDocument()
      expect(screen.getByText('Links & Resources')).toBeInTheDocument()
      expect(screen.getByText('AI Insights')).toBeInTheDocument()
    })
  })

  it('loads and displays company research data', async () => {
    renderCompanyResearchPanel()

    await waitForLoading()

    await waitFor(() => {
      expect(screen.getByText('Test Corp')).toBeInTheDocument()
      // Use getAllByText since there are multiple elements with these texts (badge + text)
      expect(screen.getAllByText('Technology').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('501-1000').length).toBeGreaterThanOrEqual(1)
      expect(screen.getByText('A leading technology company')).toBeInTheDocument()
    })
  })

  it('displays competitors in details tab', async () => {
    renderCompanyResearchPanel()

    await waitForLoading()

    // Click Details tab
    const detailsTab = screen.getByTestId('tab-details')
    fireEvent.click(detailsTab)

    await waitFor(() => {
      expect(screen.getByText('Competitor 1')).toBeInTheDocument()
      expect(screen.getByText('Competitor 2')).toBeInTheDocument()
    })
  })

  it('edit research opens inline edit mode with existing data', async () => {
    renderCompanyResearchPanel()

    await waitForLoading()

    await waitFor(() => {
      const editButton = screen.getByRole('button', { name: /edit/i })
      fireEvent.click(editButton)
    })

    // In edit mode, the form fields should be visible
    await waitFor(() => {
      expect(screen.getByLabelText('Company Name')).toHaveValue('Test Corp')
      expect(screen.getByLabelText('Industry')).toHaveValue('Technology')
    })
  })

  it('updates research successfully', async () => {
    ;(enhancedApplicationsApi.updateResearch as any).mockResolvedValue({
      data: { ...mockResearch, company_name: 'Updated Corp' }
    })

    renderCompanyResearchPanel()

    await waitForLoading()

    await waitFor(() => {
      const editButton = screen.getByRole('button', { name: /edit/i })
      fireEvent.click(editButton)
    })

    await waitFor(() => {
      const nameInput = screen.getByLabelText('Company Name')
      fireEvent.change(nameInput, { target: { value: 'Updated Corp' } })
    })

    const saveButton = screen.getByRole('button', { name: /save/i })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.updateResearch).toHaveBeenCalledWith('app-1', expect.objectContaining({
        company_name: 'Updated Corp',
      }))
    })
  })

  it('creates research successfully when none exists', async () => {
    ;(enhancedApplicationsApi.getResearch as any).mockResolvedValue({ data: null })
    ;(enhancedApplicationsApi.createResearch as any).mockResolvedValue({
      data: { ...mockResearch, id: 'research-new', company_name: 'New Research' }
    })

    renderCompanyResearchPanel()

    await waitForLoading()

    await waitFor(() => {
      const createButton = screen.getByRole('button', { name: /create research/i })
      fireEvent.click(createButton)
    })

    await waitFor(() => {
      expect(screen.getByLabelText('Company Name')).toBeInTheDocument()
    })

    await waitFor(() => {
      const nameInput = screen.getByLabelText('Company Name')
      fireEvent.change(nameInput, { target: { value: 'New Research' } })
    })

    const saveButton = screen.getByRole('button', { name: /create/i })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.createResearch).toHaveBeenCalledWith('app-1', expect.objectContaining({
        company_name: 'New Research',
      }))
    })
  })

  it('displays AI insights tab with empty state', async () => {
    renderCompanyResearchPanel()

    await waitForLoading()

    // Switch to AI tab
    const aiTab = screen.getByTestId('tab-ai')
    fireEvent.click(aiTab)

    await waitFor(() => {
      expect(screen.getByText('AI Summary')).toBeInTheDocument()
      expect(screen.getByText('Key Insights')).toBeInTheDocument()
      expect(screen.getByText('Interview Tips')).toBeInTheDocument()
      expect(screen.getByText('Questions to Ask')).toBeInTheDocument()
      expect(screen.getByText('Red Flags')).toBeInTheDocument()
      // Should show empty state messages
      expect(screen.getByText('No AI summary available. Generate one from the job analysis.')).toBeInTheDocument()
    })
  })
})