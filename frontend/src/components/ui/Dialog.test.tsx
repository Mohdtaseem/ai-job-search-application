import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '../ui/Dialog'
import { Button } from '../ui/Button'
import { useState } from 'react'

// Mock Button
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

// Mock lucide-react
vi.mock('lucide-react', () => ({
  X: () => <svg data-testid="close-icon" aria-hidden="true" />,
}))

// Test parent component for controlled dialog
function ControlledDialogParent({
  initialOpen = true,
  onOpenChange
}: {
  initialOpen?: boolean
  onOpenChange?: (open: boolean) => void
}) {
  const [open, setOpen] = useState(initialOpen)

  const handleOpenChange = (newOpen: boolean) => {
    setOpen(newOpen)
    onOpenChange?.(newOpen)
  }

  return (
    <Dialog open={open}>
      <DialogContent onOpenChange={handleOpenChange}>
        <DialogHeader>
          <DialogTitle>Test Dialog</DialogTitle>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  )
}

// Test parent component for uncontrolled dialog
function UncontrolledDialogParent({
  initialOpen = true
}: {
  initialOpen?: boolean
}) {
  const [open, setOpen] = useState(initialOpen)

  // In uncontrolled mode, DialogContent manages its own state
  // We just pass the initial open prop
  return (
    <Dialog open={open}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Uncontrolled Dialog</DialogTitle>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  )
}

describe('Dialog', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    document.body.style.overflow = ''
  })

  afterEach(() => {
    document.body.style.overflow = ''
  })

  describe('Controlled mode', () => {
    it('opens when open=true', () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()
      expect(screen.getByText('Test Dialog')).toBeInTheDocument()
    })

    it('does not render when open=false', () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={false} onOpenChange={onOpenChange} />)

      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })

    it('closes when close button is clicked and calls onOpenChange(false) exactly once', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      // Click close button
      const closeButton = screen.getByTestId('close-icon').closest('button')
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      // onOpenChange should be called exactly once with false
      expect(onOpenChange).toHaveBeenCalledTimes(1)
      expect(onOpenChange).toHaveBeenCalledWith(false)
    })

    it('closes when backdrop is clicked and calls onOpenChange(false) exactly once', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      // Click backdrop (the overlay)
      const backdropDiv = document.querySelector('.fixed.inset-0.bg-slate-900\\/40') as HTMLElement
      fireEvent.click(backdropDiv!)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(onOpenChange).toHaveBeenCalledTimes(1)
      expect(onOpenChange).toHaveBeenCalledWith(false)
    })

    it('closes when Escape key is pressed and calls onOpenChange(false) exactly once', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      // Press Escape
      fireEvent.keyDown(document, { key: 'Escape' })

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(onOpenChange).toHaveBeenCalledTimes(1)
      expect(onOpenChange).toHaveBeenCalledWith(false)
    })

    it('parent can reopen the dialog after closing', async () => {
      const onOpenChange = vi.fn()
      let renderKey = 0

      const { rerender } = render(
        <ControlledDialogParent key={renderKey} initialOpen={true} onOpenChange={onOpenChange} />
      )

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      // Close via close button
      const closeButton = screen.getByTestId('close-icon').closest('button')
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(onOpenChange).toHaveBeenCalledWith(false)

      // Parent reopens by changing key (forces remount with new initial state)
      onOpenChange.mockClear()
      renderKey++
      rerender(
        <ControlledDialogParent key={renderKey} initialOpen={true} onOpenChange={onOpenChange} />
      )

      await waitFor(() => {
        expect(screen.getByRole('dialog')).toBeInTheDocument()
      })

      // onOpenChange should NOT be called on reopen (only on close)
      expect(onOpenChange).not.toHaveBeenCalled()
    })

    it('does not call onOpenChange when open prop changes to true', () => {
      const onOpenChange = vi.fn()
      let renderKey = 0

      const { rerender } = render(
        <ControlledDialogParent key={renderKey} initialOpen={false} onOpenChange={onOpenChange} />
      )

      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

      // Parent opens dialog by changing key
      renderKey++
      rerender(
        <ControlledDialogParent key={renderKey} initialOpen={true} onOpenChange={onOpenChange} />
      )

      expect(screen.getByRole('dialog')).toBeInTheDocument()
      // onOpenChange should NOT be called when opening
      expect(onOpenChange).not.toHaveBeenCalled()
    })

    it('body overflow is hidden when dialog is open', () => {
      render(<ControlledDialogParent initialOpen={true} onOpenChange={vi.fn()} />)

      expect(document.body.style.overflow).toBe('hidden')
    })

    it('body overflow is restored when dialog closes', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      expect(document.body.style.overflow).toBe('hidden')

      // Close dialog
      const closeButton = screen.getByTestId('close-icon').closest('button')
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(document.body.style.overflow).toBe('')
    })
  })

  describe('Uncontrolled mode', () => {
    it('opens when open=true (uncontrolled)', () => {
      render(<UncontrolledDialogParent initialOpen={true} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })

    it('closes when close button is clicked (uncontrolled)', async () => {
      render(<UncontrolledDialogParent initialOpen={true} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      const closeButton = screen.getByTestId('close-icon').closest('button')
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })
    })

    it('closes when backdrop is clicked (uncontrolled)', async () => {
      render(<UncontrolledDialogParent initialOpen={true} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      const backdropDiv = document.querySelector('.fixed.inset-0.bg-slate-900\\/40') as HTMLElement
      fireEvent.click(backdropDiv!)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })
    })

    it('closes when Escape key is pressed (uncontrolled)', async () => {
      render(<UncontrolledDialogParent initialOpen={true} />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      fireEvent.keyDown(document, { key: 'Escape' })

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })
    })

    it('body overflow is managed correctly in uncontrolled mode', async () => {
      render(<UncontrolledDialogParent initialOpen={true} />)

      expect(document.body.style.overflow).toBe('hidden')

      const closeButton = screen.getByTestId('close-icon').closest('button')
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(document.body.style.overflow).toBe('')
    })
  })

  describe('Dialog with Footer and Cancel button', () => {
    it('works with Cancel button in footer calling onOpenChange', async () => {
      const onOpenChange = vi.fn()

      function TestComponent() {
        const [open, setOpen] = useState(true)
        const handleOpenChange = (newOpen: boolean) => {
          setOpen(newOpen)
          onOpenChange(newOpen)
        }

        return (
          <Dialog open={open}>
            <DialogContent onOpenChange={handleOpenChange}>
              <DialogHeader>
                <DialogTitle>Test Dialog</DialogTitle>
              </DialogHeader>
              <DialogFooter>
                <Button variant="outline" onClick={() => handleOpenChange(false)}>
                  Cancel
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        )
      }

      render(<TestComponent />)

      expect(screen.getByRole('dialog')).toBeInTheDocument()

      const cancelButton = screen.getByRole('button', { name: /cancel/i })
      fireEvent.click(cancelButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(onOpenChange).toHaveBeenCalledTimes(1)
      expect(onOpenChange).toHaveBeenCalledWith(false)
    })
  })

  describe('Dialog sub-components', () => {
    it('renders DialogHeader, DialogTitle, DialogDescription correctly', () => {
      render(
        <ControlledDialogParent initialOpen={true} onOpenChange={vi.fn()} />
      )

      expect(screen.getByRole('heading', { name: /test dialog/i })).toBeInTheDocument()
    })

    it('renders DialogFooter correctly', () => {
      function TestComponent() {
        const [open, setOpen] = useState(true)
        const handleOpenChange = (newOpen: boolean) => setOpen(newOpen)

        return (
          <Dialog open={open}>
            <DialogContent onOpenChange={handleOpenChange}>
              <DialogFooter>
                <Button>Action</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        )
      }

      render(<TestComponent />)

      expect(screen.getByRole('button', { name: /action/i })).toBeInTheDocument()
    })

    it('applies custom className to DialogContent', () => {
      function TestComponent() {
        const [open, setOpen] = useState(true)
        const handleOpenChange = (newOpen: boolean) => setOpen(newOpen)

        return (
          <Dialog open={open}>
            <DialogContent onOpenChange={handleOpenChange} className="custom-class">
              <DialogHeader>
                <DialogTitle>Test</DialogTitle>
              </DialogHeader>
            </DialogContent>
          </Dialog>
        )
      }

      render(<TestComponent />)

      const dialogContent = screen.getByRole('dialog')
      expect(dialogContent).toHaveClass('custom-class')
    })
  })

  describe('Multiple close triggers do not cause duplicate callbacks', () => {
    it('close button click does not double-call onOpenChange', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      const closeButton = screen.getByTestId('close-icon').closest('button')

      // Click close button multiple times rapidly
      fireEvent.click(closeButton)
      fireEvent.click(closeButton)
      fireEvent.click(closeButton)

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      // Should only be called once (first click closes, subsequent clicks do nothing as dialog is closed)
      expect(onOpenChange).toHaveBeenCalledTimes(1)
    })

    it('Escape key press does not double-call onOpenChange', async () => {
      const onOpenChange = vi.fn()
      render(<ControlledDialogParent initialOpen={true} onOpenChange={onOpenChange} />)

      // Press Escape multiple times rapidly
      fireEvent.keyDown(document, { key: 'Escape' })
      fireEvent.keyDown(document, { key: 'Escape' })

      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      })

      expect(onOpenChange).toHaveBeenCalledTimes(1)
    })
  })
})