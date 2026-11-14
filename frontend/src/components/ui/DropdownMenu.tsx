import { Fragment, ReactNode, useRef, useState, useEffect } from 'react'
import { clsx } from 'clsx'

interface DropdownMenuProps {
  children: ReactNode
}

interface DropdownMenuTriggerProps {
  asChild?: boolean
  children: ReactNode
}

interface DropdownMenuContentProps {
  align?: 'start' | 'end' | 'center'
  children: ReactNode
  className?: string
}

interface DropdownMenuItemProps {
  onClick?: () => void
  className?: string
  children: ReactNode
  disabled?: boolean
  inset?: boolean
}

interface DropdownMenuSeparatorProps {
  className?: string
}

interface DropdownMenuLabelProps {
  className?: string
  children: ReactNode
}

interface DropdownMenuGroupProps {
  children: ReactNode
}

export function DropdownMenu({ children }: DropdownMenuProps) {
  return <Fragment>{children}</Fragment>
}

export function DropdownMenuTrigger({ asChild, children }: DropdownMenuTriggerProps) {
  if (asChild && typeof children === 'object' && children !== null && 'props' in children) {
    return children as ReactNode
  }
  return <>{children}</>
}

export function DropdownMenuContent({
  align = 'end',
  children,
  className = '',
}: DropdownMenuContentProps) {
  const [isOpen, setIsOpen] = useState(false)
  const contentRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLDivElement>(null)

  // Handle click outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        contentRef.current &&
        !contentRef.current.contains(event.target as Node) &&
        triggerRef.current &&
        !triggerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false)
      }
    }

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false)
      }
    }

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEscape)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [isOpen])

  return (
    <div className="relative inline-block">
      <div ref={triggerRef} className="inline-block" onClick={(e) => { e.stopPropagation(); setIsOpen(!isOpen); }}>
        {children}
      </div>
      {isOpen && (
        <div
          ref={contentRef}
          className={clsx(
            'fixed z-50 mt-1.5 w-56 origin-top-right rounded-xl glass-strong animate-scale-in shadow-lg',
            align === 'end' ? 'right-0' : align === 'start' ? 'left-0' : 'left-1/2 -translate-x-1/2',
            className
          )}
          style={{ minWidth: '160px' }}
        >
          <div className="py-1">{children}</div>
        </div>
      )}
    </div>
  )
}

export function DropdownMenuItem({
  onClick,
  className = '',
  children,
  disabled = false,
  inset = false,
}: DropdownMenuItemProps) {
  const handleClick = () => {
    if (!disabled && onClick) onClick()
  }
  return (
    <button
      onClick={handleClick}
      disabled={disabled}
      className={clsx(
        'w-full flex items-center gap-2 px-3 py-2 text-sm text-left outline-none transition-colors',
        'hover:bg-white/50 focus:bg-white/50',
        'text-slate-700',
        disabled ? 'opacity-50 cursor-not-allowed' : '',
        inset && 'pl-8',
        className
      )}
    >
      {children}
    </button>
  )
}

export function DropdownMenuLabel({ className = '', children }: DropdownMenuLabelProps) {
  return (
    <div className={clsx('px-3 py-2 text-xs font-medium text-slate-500 uppercase', className)}>
      {children}
    </div>
  )
}

export function DropdownMenuSeparator({ className = '' }: DropdownMenuSeparatorProps) {
  return <hr className={clsx('my-1 border-inherit/50', className)} />
}

export function DropdownMenuGroup({ children }: DropdownMenuGroupProps) {
  return <div>{children}</div>
}