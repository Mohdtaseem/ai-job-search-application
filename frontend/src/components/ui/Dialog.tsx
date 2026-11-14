import { Fragment, ReactNode, useEffect, useRef, useState, useCallback } from 'react'
import { X } from 'lucide-react'
import { clsx } from 'clsx'

interface DialogProps {
  open: boolean
  children: ReactNode
}

export function Dialog({ open, children }: DialogProps) {
  return <>{open ? children : null}</>
}

interface DialogTriggerProps {
  asChild?: boolean
  children: ReactNode
}

export function DialogTrigger({ asChild, children }: DialogTriggerProps) {
  if (asChild && typeof children === 'object' && children !== null && 'props' in children) {
    return children as ReactNode
  }
  return <>{children}</>
}

interface DialogContentProps {
  children: ReactNode
  className?: string
  open?: boolean
  onOpenChange?: (open: boolean) => void
}

export function DialogContent({ children, className = '', open = true, onOpenChange }: DialogContentProps) {
  const contentRef = useRef<HTMLDivElement>(null)
  const isControlled = onOpenChange !== undefined

  // Uncontrolled mode: use internal state
  const [uncontrolledOpen, setUncontrolledOpen] = useState(open)

  // Determine effective open state
  const effectiveOpen = isControlled ? open : uncontrolledOpen

  const handleClose = useCallback(() => {
    if (isControlled) {
      onOpenChange?.(false)
    } else {
      setUncontrolledOpen(false)
    }
  }, [isControlled, onOpenChange])

  // Escape key handler
  useEffect(() => {
    if (!effectiveOpen) return

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleClose()
      }
    }
    document.addEventListener('keydown', handleEscape)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', handleEscape)
      document.body.style.overflow = ''
    }
  }, [effectiveOpen, handleClose])

  if (!effectiveOpen) return null

  return (
    <Fragment>
      <div
        className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-sm animate-fade-in"
        onClick={handleClose}
        aria-hidden="true"
      />
      <div
        ref={contentRef}
        className={clsx(
          'fixed z-50 left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-lg rounded-2xl glass-strong animate-scale-in shadow-2xl',
          className
        )}
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={handleClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-400 hover:text-slate-600 hover:bg-white/50 transition-colors"
          aria-label="Close"
        >
          <X className="h-5 w-5" />
        </button>
        {children}
      </div>
    </Fragment>
  )
}

interface DialogHeaderProps {
  children: ReactNode
  className?: string
}

export function DialogHeader({ children, className = '' }: DialogHeaderProps) {
  return <div className={clsx('mb-4', className)}>{children}</div>
}

interface DialogTitleProps {
  children: ReactNode
  className?: string
}

export function DialogTitle({ children, className = '' }: DialogTitleProps) {
  return <h2 className={clsx('text-lg font-semibold text-slate-900', className)}>{children}</h2>
}

interface DialogDescriptionProps {
  children: ReactNode
  className?: string
}

export function DialogDescription({ children, className = '' }: DialogDescriptionProps) {
  return <p className={clsx('mt-1 text-sm text-slate-500', className)}>{children}</p>
}

interface DialogFooterProps {
  children: ReactNode
  className?: string
}

export function DialogFooter({ children, className = '' }: DialogFooterProps) {
  return <div className={clsx('mt-6 flex justify-end gap-3', className)}>{children}</div>
}