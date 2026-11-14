import { Fragment, ReactNode, useEffect, useRef, useState, useContext, createContext } from 'react'
import React from 'react'
import { clsx } from 'clsx'

interface PopoverProps {
  children: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}

export function Popover({ children, open: controlledOpen, onOpenChange }: PopoverProps) {
  const [uncontrolledOpen, setUncontrolledOpen] = useState(false)
  const open = controlledOpen ?? uncontrolledOpen
  const setOpen = controlledOpen ? (onOpenChange ?? (() => {})) : setUncontrolledOpen

  return (
    <PopoverContext.Provider value={{ open, setOpen }}>
      {children}
    </PopoverContext.Provider>
  )
}

interface PopoverContextValue {
  open: boolean
  setOpen: (open: boolean) => void
}

const PopoverContext = createContext<PopoverContextValue | null>(null)

function usePopoverContext() {
  const context = useContext(PopoverContext)
  if (!context) {
    throw new Error('Popover components must be used within Popover')
  }
  return context
}

interface PopoverTriggerProps {
  asChild?: boolean
  children: ReactNode
}

export function PopoverTrigger({ asChild, children }: PopoverTriggerProps) {
  const { open, setOpen } = usePopoverContext()

  if (asChild && typeof children === 'object' && children !== null && 'props' in children) {
    return (
      <Fragment>
        {React.cloneElement(children as React.ReactElement, {
          onClick: (e: React.MouseEvent) => {
            e.stopPropagation()
            setOpen(!open)
            ;(children as React.ReactElement).props.onClick?.(e)
          },
        })}
      </Fragment>
    )
  }

  return (
    <button
      type="button"
      onClick={() => setOpen(!open)}
      className="w-full"
    >
      {children}
    </button>
  )
}

interface PopoverContentProps {
  children: ReactNode
  className?: string
  align?: 'start' | 'end' | 'center'
  side?: 'top' | 'bottom' | 'left' | 'right'
  sideOffset?: number
}

export function PopoverContent({ children, className = '', align: _align, side: _side, sideOffset: _sideOffset }: PopoverContentProps) {
  const { open, setOpen } = usePopoverContext()
  const contentRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        contentRef.current &&
        !contentRef.current.contains(event.target as Node) &&
        triggerRef.current &&
        !triggerRef.current.contains(event.target as Node)
      ) {
        setOpen(false)
      }
    }

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false)
      }
    }

    if (open) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEscape)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [open, setOpen])

  if (!open) return null

  return (
    <Fragment>
      <div
        className="fixed inset-0 z-50 bg-slate-900/30 backdrop-blur-sm"
        onClick={() => setOpen(false)}
        aria-hidden="true"
      />
      <div
        ref={contentRef}
        className={clsx(
          'fixed z-50 w-full max-w-[16rem] rounded-xl glass-strong animate-scale-in',
          className
        )}
        role="dialog"
        aria-modal="true"
      >
        <div className="py-1">{children}</div>
      </div>
    </Fragment>
  )
}

export { Popover as PopoverPrimitive }