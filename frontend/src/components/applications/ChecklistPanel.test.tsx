import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { ChecklistPanel } from './ChecklistPanel'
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
    listChecklist: vi.fn(),
    createChecklistItem: vi.fn(),
    updateChecklistItem: vi.fn(),
    deleteChecklistItem: vi.fn(),
    reorderChecklist: vi.fn(),
  },
  pollTaskStatus: vi.fn(),
}))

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

// Mock date-fns
// Reference "now" for the test: Jan 15, 2024
const TEST_NOW = new Date('2024-01-15T10:00:00Z')

vi.mock('date-fns', () => ({
  format: vi.fn((date: Date, formatStr: string) => {
    if (formatStr === 'MMM d, yyyy') return 'Jan 15, 2024'
    if (formatStr === 'MMM d') return 'Jan 15'
    if (formatStr === 'MMM d, yyyy HH:mm') return 'Jan 15, 2024 10:00'
    if (formatStr === 'MMM d, HH:mm') return 'Jan 15, 10:00'
    return 'Jan 15, 2024'
  }),
  formatDistanceToNow: vi.fn(() => 'in 2 days'),
  isPast: vi.fn((date: Date) => date < TEST_NOW),
  isToday: vi.fn((date: Date) => date.toDateString() === TEST_NOW.toDateString()),
  isTomorrow: vi.fn((date: Date) => {
    const tomorrow = new Date(TEST_NOW)
    tomorrow.setDate(tomorrow.getDate() + 1)
    return date.toDateString() === tomorrow.toDateString()
  }),
  addDays: vi.fn((date: Date, days: number) => new Date(date.getTime() + days * 86400000)),
  addHours: vi.fn((date: Date, hours: number) => new Date(date.getTime() + hours * 3600000)),
  parseISO: vi.fn((str: string) => new Date(str)),
}))

// Mock lucide-react
vi.mock('lucide-react', () => ({
  FileText: () => <svg data-testid="file-text-icon" aria-hidden="true" />,
  CheckCircle: () => <svg data-testid="check-circle-icon" aria-hidden="true" />,
  Circle: () => <svg data-testid="circle-icon" aria-hidden="true" />,
  Plus: () => <svg data-testid="plus-icon" aria-hidden="true" />,
  Edit2: () => <svg data-testid="edit-icon" aria-hidden="true" />,
  Trash2: () => <svg data-testid="trash-icon" aria-hidden="true" />,
  Loader2: () => <svg data-testid="loader-icon" aria-hidden="true" />,
  MoreVertical: () => <svg data-testid="more-vertical-icon" aria-hidden="true" />,
  AlertCircle: () => <svg data-testid="alert-circle-icon" aria-hidden="true" />,
  Calendar: () => <svg data-testid="calendar-icon" aria-hidden="true" />,
  Upload: () => <svg data-testid="upload-icon" aria-hidden="true" />,
  ExternalLink: () => <svg data-testid="external-link-icon" aria-hidden="true" />,
  ArrowUp: () => <svg data-testid="arrow-up-icon" aria-hidden="true" />,
  ArrowDown: () => <svg data-testid="arrow-down-icon" aria-hidden="true" />,
  X: () => <svg data-testid="x-icon" aria-hidden="true" />,
  Check: () => <svg data-testid="check-icon" aria-hidden="true" />,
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
            data-testid={variant === 'primary' ? 'primary-button' : variant === 'outline' ? 'outline-button' : variant === 'ghost' ? 'ghost-button' : variant === 'danger' ? 'danger-button' : variant === 'secondary' ? 'secondary-button' : 'button'}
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

// Dialog state
let dialogOpenState = false
let dialogOnOpenChange: ((open: boolean) => void) | null = null

// DropdownMenu state
let dropdownOpenState = false

vi.mock('../ui/Select', () => {
  const { forwardRef, createContext, useContext, useState, useRef, useId } = require('react')

  // Create a context for the compound select components (matching the real implementation)
  const CompoundSelectContext = createContext<any>(null)

  function useCompoundSelectContext() {
    const context = useContext(CompoundSelectContext)
    if (!context) {
      throw new Error('Compound Select components must be used within Select')
    }
    return context
  }

  // Counter for generating unique trigger IDs
  let selectInstanceCounter = 0

  const SelectRoot = forwardRef<any, any>(({ children, value, onValueChange, defaultValue, disabled, className, id, ...props }, ref) => {
    const [open, setOpen] = useState(false)
    const triggerRef = useRef<HTMLButtonElement>(null)
    // Generate unique triggerId for each SelectRoot instance
    const instanceId = useId ? useId() : `select-${++selectInstanceCounter}`
    const triggerId = id || instanceId
    const contextValue = { value, onValueChange, disabled, open, setOpen, triggerRef, placeholder: defaultValue, triggerId }
    return (
      <CompoundSelectContext.Provider value={contextValue}>
        <div className={className} ref={ref} {...props}>
          {children}
        </div>
      </CompoundSelectContext.Provider>
    )
  })

  const SelectTrigger = forwardRef<HTMLButtonElement, any>(({ children, className, id, ...props }, ref) => {
    const context = useCompoundSelectContext()
    const triggerId = id || context.triggerId
    return (
      <button
        ref={ref}
        id={triggerId}
        type="button"
        role="combobox"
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
  }
})

vi.mock('../ui/Dialog', () => ({
  Dialog: ({ open, children, onOpenChange }: any) => {
    dialogOpenState = open !== undefined ? open : dialogOpenState
    dialogOnOpenChange = onOpenChange || null
    return dialogOpenState ? <div data-testid="dialog">{children}</div> : null
  },
  DialogTrigger: ({ children }: any) => <div>{children}</div>,
  DialogContent: ({ children, className, onOpenChange }: any) => (
    <div className={className} data-testid="dialog-content">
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

vi.mock('../ui/DropdownMenu', () => {
  const { forwardRef, isValidElement, cloneElement } = require('react')

  return {
    DropdownMenu: ({ children }: any) => <div data-testid="dropdown-menu">{children}</div>,
    DropdownMenuTrigger: forwardRef<any, any>(({ children, asChild, ...props }, ref) => {
      if (asChild && isValidElement(children)) {
        return cloneElement(children, {
          ref,
          onClick: (e: any) => {
            dropdownOpenState = !dropdownOpenState
            children.props.onClick?.(e)
          },
          ...props,
        })
      }
      return (
        <div ref={ref} onClick={() => { dropdownOpenState = !dropdownOpenState }} {...props}>
          {children}
        </div>
      )
    }),
    DropdownMenuContent: ({ children, align }: any) => {
      // Always render content for testing
      return <div data-testid="dropdown-content">{children}</div>
    },
    DropdownMenuItem: ({ children, onClick, className }: any) => (
      <button onClick={() => { dropdownOpenState = false; onClick?.() }} className={className} data-testid="dropdown-item" role="menuitem">
        {children}
      </button>
    ),
    DropdownMenuSeparator: () => <hr data-testid="dropdown-separator" />,
  }
})

const mockChecklistItems = [
  {
    id: 'item-1',
    application_id: 'app-1',
    title: 'Tailored CV for this role',
    description: 'Customize CV to match job requirements',
    category: 'documents' as const,
    is_required: true,
    is_completed: false,
    due_date: '2024-01-15T23:59:00Z',
    document_id: 'doc-1',
    external_url: '',
    sort_order: 0,
    created_at: '2024-01-01T10:00:00Z',
    updated_at: '2024-01-01T10:00:00Z',
  },
  {
    id: 'item-2',
    application_id: 'app-1',
    title: 'Cover letter draft',
    description: 'Write compelling cover letter',
    category: 'documents' as const,
    is_required: true,
    is_completed: true,
    due_date: '2024-01-10T23:59:00Z',
    document_id: null,
    external_url: '',
    sort_order: 1,
    created_at: '2024-01-02T10:00:00Z',
    updated_at: '2024-01-02T10:00:00Z',
  },
  {
    id: 'item-3',
    application_id: 'app-1',
    title: 'Company research',
    description: 'Research company culture, values, recent news',
    category: 'preparation' as const,
    is_required: false,
    is_completed: false,
    due_date: '2024-01-20T23:59:00Z',
    document_id: null,
    external_url: 'https://example.com/company',
    sort_order: 0,
    created_at: '2024-01-03T10:00:00Z',
    updated_at: '2024-01-03T10:00:00Z',
  },
  {
    id: 'item-4',
    application_id: 'app-1',
    title: 'Portfolio preparation',
    description: 'Prepare portfolio for interview',
    category: 'preparation' as const,
    is_required: false,
    is_completed: true,
    due_date: null,
    document_id: null,
    external_url: '',
    sort_order: 1,
    created_at: '2024-01-04T10:00:00Z',
    updated_at: '2024-01-04T10:00:00Z',
  },
]

const renderChecklistPanel = (overrides = {}) => {
  // Reset dialog state
  dialogOpenState = false
  dialogOnOpenChange = null
  dropdownOpenState = false
  return render(
    <ChecklistPanel
      applicationId="app-1"
      {...overrides}
    />
  )
}

describe('ChecklistPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // Mock listChecklist to filter by category when provided
    ;(enhancedApplicationsApi.listChecklist as any).mockImplementation((_appId: string, category?: string) => {
      if (category && category !== 'all') {
        return Promise.resolve({ data: mockChecklistItems.filter(item => item.category === category) })
      }
      return Promise.resolve({ data: mockChecklistItems })
    })
    document.body.querySelectorAll('[role="alert"]').forEach(el => el.remove())
  })

  it('renders checklist panel with title and progress', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText('Document Checklist')).toBeInTheDocument()
      // Component shows "2/4" completed count
      expect(screen.getByText('2/4')).toBeInTheDocument()
    })
  })

  it('displays checklist items grouped by category', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      // Category headers are h4 elements inside the category section with a description paragraph
      // Use getAllByRole to find all headings, then filter by the one with adjacent description
      const documentsHeaders = screen.getAllByRole('heading', { name: /Documents/i })
      const preparationHeaders = screen.getAllByRole('heading', { name: /Preparation/i })
      // The category header has a sibling p element with the description
      const documentsCategoryHeader = documentsHeaders.find(h => h.nextElementSibling?.textContent?.includes('CV, cover letter'))
      const preparationCategoryHeader = preparationHeaders.find(h => h.nextElementSibling?.textContent?.includes('Research, interview prep'))
      expect(documentsCategoryHeader).toBeInTheDocument()
      expect(preparationCategoryHeader).toBeInTheDocument()
    })
  })

  it('displays completed items with checkmark', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      // Find the item card for "Cover letter draft" which is completed
      const itemCard = screen.getByText('Cover letter draft').closest('[class*="hover:bg-gray-50"]')
      expect(itemCard).toBeInTheDocument()
      // Should have check-circle icon (completed) in the toggle button
      expect(within(itemCard).getByTestId('check-circle-icon')).toBeInTheDocument()
    })
  })

  it('displays pending items with empty circle', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      // Find the item card for "Tailored CV for this role" which is pending
      const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
      expect(itemCard).toBeInTheDocument()
      // Should have circle-icon (empty circle) in the toggle button
      expect(within(itemCard).getByTestId('circle-icon')).toBeInTheDocument()
    })
  })

  it('shows due dates for items', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      // Find the item card for "Tailored CV for this role"
      const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
      expect(itemCard).toBeInTheDocument()
      // Should show due date - component formats as "Jan 15, 2024" with date-fns mock
      expect(within(itemCard).getByText(/Jan 15, 2024/i)).toBeInTheDocument()
    })
  })

  it('shows category badges', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      // Category badges should be visible for each item
      // There are multiple items with "Documents" and "Preparation" badges
      const documentsBadges = screen.getAllByText('Documents')
      expect(documentsBadges.length).toBeGreaterThanOrEqual(2)
      const preparationBadges = screen.getAllByText('Preparation')
      expect(preparationBadges.length).toBeGreaterThanOrEqual(2)
    })
  })

  it('shows required badge on required items', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
      expect(within(itemCard).getByText('Required')).toBeInTheDocument()
    })
  })

  it('shows external link indicator', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      const itemCard = screen.getByText('Company research').closest('[class*="hover:bg-gray-50"]')
      expect(within(itemCard).getByText('Link')).toBeInTheDocument()
    })
  })

  it('shows document attached badge', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
      expect(within(itemCard).getByText('Document attached')).toBeInTheDocument()
    })
  })

  it('add item button opens create dialog', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      const addButton = screen.getByRole('button', { name: /add item/i })
      fireEvent.click(addButton)
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /add checklist item/i })).toBeInTheDocument()
    })
  })

  it('edit item opens dialog with existing data', async () => {
    renderChecklistPanel()

    // Wait for items to load
    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
    })

    // Find the dropdown menu for the item - go up to the card div
    const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
    expect(itemCard).toBeInTheDocument()

    // Find the dropdown trigger (the one with MoreVertical icon, not the toggle button)
    const dropdownTrigger = within(itemCard).getByTestId('more-vertical-icon').closest('button')
    expect(dropdownTrigger).toBeInTheDocument()
    fireEvent.click(dropdownTrigger)

    // Find the dropdown content associated with this trigger
    const dropdownMenu = dropdownTrigger.closest('[data-testid="dropdown-menu"]')
    expect(dropdownMenu).toBeInTheDocument()
    const dropdownContent = within(dropdownMenu).getByTestId('dropdown-content')

    await waitFor(() => {
      const editButton = within(dropdownContent).getByRole('menuitem', { name: /edit/i })
      fireEvent.click(editButton)
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /edit checklist item/i })).toBeInTheDocument()
      expect(screen.getByDisplayValue('Tailored CV for this role')).toBeInTheDocument()
      expect(screen.getByDisplayValue('Customize CV to match job requirements')).toBeInTheDocument()
    })
  })

  it('updates checklist item successfully', async () => {
    ;(enhancedApplicationsApi.updateChecklistItem as any).mockResolvedValue({
      data: { ...mockChecklistItems[0], title: 'Updated CV' }
    })

    renderChecklistPanel()

    // Wait for items to load
    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
    })

    // Find the dropdown menu for the item
    const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
    expect(itemCard).toBeInTheDocument()

    // Find the dropdown trigger (the one with MoreVertical icon)
    const dropdownTrigger = within(itemCard).getByTestId('more-vertical-icon').closest('button')
    expect(dropdownTrigger).toBeInTheDocument()
    fireEvent.click(dropdownTrigger)

    // Find the dropdown content associated with this trigger
    const dropdownMenu = dropdownTrigger.closest('[data-testid="dropdown-menu"]')
    expect(dropdownMenu).toBeInTheDocument()
    const dropdownContent = within(dropdownMenu).getByTestId('dropdown-content')

    await waitFor(() => {
      const editButton = within(dropdownContent).getByRole('menuitem', { name: /edit/i })
      fireEvent.click(editButton)
    })

    await waitFor(() => {
      const titleInput = screen.getByLabelText('Title *')
      fireEvent.change(titleInput, { target: { value: 'Updated CV' } })
    })

    const saveButton = screen.getByRole('button', { name: /save changes/i })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.updateChecklistItem).toHaveBeenCalledWith('app-1', 'item-1', expect.objectContaining({
        title: 'Updated CV',
      }))
    })
  })

  it('toggles item completion status', async () => {
    ;(enhancedApplicationsApi.updateChecklistItem as any).mockResolvedValue({
      data: { ...mockChecklistItems[0], is_completed: true }
    })

    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
    })

    // Click the checkbox button to toggle
    const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
    const toggleButton = within(itemCard).getByRole('button', { name: /complete/i })
    fireEvent.click(toggleButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.updateChecklistItem).toHaveBeenCalledWith('app-1', 'item-1', expect.objectContaining({
        is_completed: true,
      }))
    })
  })

  it('reorders items with move up/down buttons', async () => {
    ;(enhancedApplicationsApi.reorderChecklist as any).mockResolvedValue({
      data: [...mockChecklistItems].reverse()
    })

    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
    })

    // Find the move down button for the first item in Documents category
    const itemCard = screen.getByText('Tailored CV for this role').closest('[class*="hover:bg-gray-50"]')
    const moveDownButton = within(itemCard).getByRole('button', { name: /move down/i })
    fireEvent.click(moveDownButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.reorderChecklist).toHaveBeenCalledWith('app-1', expect.arrayContaining(['item-1', 'item-2']))
    })
  })

  it('deletes item with confirmation', async () => {
    ;(enhancedApplicationsApi.deleteChecklistItem as any).mockResolvedValue({})

    renderChecklistPanel()

    vi.spyOn(window, 'confirm').mockReturnValue(true)

    await waitFor(() => {
      expect(screen.getByText('Cover letter draft')).toBeInTheDocument()
    })

    // Find the dropdown menu for the item
    const itemCard = screen.getByText('Cover letter draft').closest('[class*="hover:bg-gray-50"]')
    expect(itemCard).toBeInTheDocument()

    // Find the dropdown trigger (the one with MoreVertical icon)
    const dropdownTrigger = within(itemCard).getByTestId('more-vertical-icon').closest('button')
    expect(dropdownTrigger).toBeInTheDocument()
    fireEvent.click(dropdownTrigger)

    // Find the dropdown content associated with this trigger
    const dropdownMenu = dropdownTrigger.closest('[data-testid="dropdown-menu"]')
    expect(dropdownMenu).toBeInTheDocument()
    const dropdownContent = within(dropdownMenu).getByTestId('dropdown-content')

    await waitFor(() => {
      const deleteButton = within(dropdownContent).getByRole('menuitem', { name: /delete/i })
      fireEvent.click(deleteButton)
    })

    await waitFor(() => {
      expect(enhancedApplicationsApi.deleteChecklistItem).toHaveBeenCalledWith('app-1', 'item-2')
    })
  })

  it('handles category filter', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
      expect(screen.getByText('Company research')).toBeInTheDocument()
    })

    // Click category filter combobox and select Documents
    const categoryFilter = screen.getByRole('combobox')
    fireEvent.click(categoryFilter)

    await waitFor(() => {
      const documentsOption = screen.getByRole('option', { name: /documents/i })
      fireEvent.click(documentsOption)
    })

    // Verify only Documents items are shown
    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
      expect(screen.getByText('Cover letter draft')).toBeInTheDocument()
      expect(screen.queryByText('Company research')).not.toBeInTheDocument()
      expect(screen.queryByText('Portfolio preparation')).not.toBeInTheDocument()
    })
  })

  it('handles empty state', async () => {
    ;(enhancedApplicationsApi.listChecklist as any).mockResolvedValue({ data: [] })

    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText('No checklist items yet')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /create first item/i })).toBeInTheDocument()
    })
  })

  it('handles loading state', async () => {
    let resolvePromise: (value: any) => void
    const promise = new Promise((resolve) => {
      resolvePromise = resolve
    })
    ;(enhancedApplicationsApi.listChecklist as any).mockReturnValue(promise)

    renderChecklistPanel()

    expect(screen.getByTestId('loader-icon')).toBeInTheDocument()

    resolvePromise!({ data: mockChecklistItems })

    await waitFor(() => {
      expect(screen.getByText('Tailored CV for this role')).toBeInTheDocument()
    })
  })

  it('handles error state', async () => {
    ;(enhancedApplicationsApi.listChecklist as any).mockRejectedValue(new Error('Failed to load'))

    renderChecklistPanel()

    await waitFor(() => {
      expect(screen.getByText(/failed to load checklist/i)).toBeInTheDocument()
    })
  })

  it('cancel button in dialog closes dialog', async () => {
    renderChecklistPanel()

    await waitFor(() => {
      const addButton = screen.getByRole('button', { name: /add item/i })
      fireEvent.click(addButton)
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /add checklist item/i })).toBeInTheDocument()
    })

    const cancelButton = screen.getByRole('button', { name: /cancel/i })
    fireEvent.click(cancelButton)

    await waitFor(() => {
      expect(screen.queryByRole('heading', { name: /add checklist item/i })).not.toBeInTheDocument()
    })
  })

  it('creates checklist item successfully', async () => {
    ;(enhancedApplicationsApi.createChecklistItem as any).mockResolvedValue({
      data: { ...mockChecklistItems[0], id: 'item-new', title: 'New Item' }
    })

    renderChecklistPanel()

    // Open dialog
    await waitFor(() => {
      const addButton = screen.getByRole('button', { name: /add item/i })
      fireEvent.click(addButton)
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /add checklist item/i })).toBeInTheDocument()
    })

    // Fill form fields
    const titleInput = screen.getByLabelText('Title *')
    fireEvent.change(titleInput, { target: { value: 'New Item' } })

    const descriptionInput = screen.getByLabelText('Description')
    fireEvent.change(descriptionInput, { target: { value: 'New item description' } })

    // Category select
    const dialogContent = screen.getByTestId('dialog-content')
    const categorySelectTrigger = within(dialogContent).getByText('Select category').closest('button')
    fireEvent.click(categorySelectTrigger)

    await waitFor(() => {
      const preparationOption = screen.getByRole('option', { name: /preparation/i })
      fireEvent.click(preparationOption)
    })

    // Due date
    const dueDateInput = screen.getByLabelText('Due Date (optional)')
    fireEvent.change(dueDateInput, { target: { value: '2024-01-25' } })

    // Submit form
    const createButton = within(dialogContent).getByRole('button', { name: /add item/i })
    fireEvent.click(createButton)

    await waitFor(() => {
      expect(enhancedApplicationsApi.createChecklistItem).toHaveBeenCalledWith('app-1', expect.objectContaining({
        title: 'New Item',
        description: 'New item description',
        category: 'preparation',
        due_date: expect.stringContaining('2024-01-25'),
      }))
    })
  })
})