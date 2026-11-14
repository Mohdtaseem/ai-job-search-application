import { ReactNode, SelectHTMLAttributes, forwardRef, useRef, useState, createContext, useContext } from 'react'
import { ChevronDown, ChevronUp, Check } from 'lucide-react'
import { clsx } from 'clsx'
import { Popover, PopoverTrigger, PopoverContent } from './Popover'

// Simple Select (native HTML select) - for backward compatibility
export interface NativeSelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'onChange'> {
  label?: string
  error?: string
  placeholder?: string
  onValueChange?: (value: string) => void
  defaultValue?: string
}

export const NativeSelect = forwardRef<HTMLSelectElement, NativeSelectProps>(
  ({ className, label, error, id, placeholder, defaultValue, onValueChange, children, ...props }, ref) => {
    const selectId = id || label?.toLowerCase().replace(/\s+/g, '-')

    return (
      <div className="w-full">
        {label && (
          <label htmlFor={selectId} className="label-base">
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={clsx(
            'input-base appearance-none bg-white/80',
            error && 'border-red-300 focus:border-red-500 focus:ring-red-200',
            className
          )}
          aria-invalid={error ? 'true' : 'false'}
          defaultValue={defaultValue}
          onChange={(e) => onValueChange?.(e.target.value)}
          {...props}
        >
          {placeholder && <option value="" disabled>{placeholder}</option>}
          {children}
        </select>
        {error && (
          <p className="error-text" role="alert">
            {error}
          </p>
        )}
      </div>
    )
  }
)

NativeSelect.displayName = 'NativeSelect'

// ============================================================================
// Compound Select Components (Radix-style)
// ============================================================================

interface CompoundSelectContextValue {
  value: string
  onValueChange: (value: string) => void
  disabled?: boolean
  open: boolean
  setOpen: (open: boolean) => void
  triggerRef: React.RefObject<HTMLButtonElement>
  placeholder?: string
}

const CompoundSelectContext = createContext<CompoundSelectContextValue | null>(null)

function useCompoundSelectContext() {
  const context = useContext(CompoundSelectContext)
  if (!context) {
    throw new Error('Compound Select components must be used within Select')
  }
  return context
}

interface SelectRootProps {
  value?: string
  defaultValue?: string
  onValueChange?: (value: string) => void
  onChange?: (value: string) => void
  disabled?: boolean
  children: ReactNode
  className?: string
  label?: string
  error?: string
  placeholder?: string
}

function SelectRoot({ value, defaultValue, onValueChange, onChange, disabled, children, className = '', label, error, placeholder }: SelectRootProps) {
  const [internalValue, setInternalValue] = useState(value ?? defaultValue ?? '')
  const [open, setOpen] = useState(false)
  const triggerRef = useRef<HTMLButtonElement>(null)

  const controlled = value !== undefined
  const currentValue = controlled ? value : internalValue

  const handleValueChange = (newValue: string) => {
    if (!controlled) {
      setInternalValue(newValue)
    }
    onValueChange?.(newValue)
    onChange?.(newValue)
    setOpen(false)
  }

  const contextValue: CompoundSelectContextValue = {
    value: currentValue,
    onValueChange: handleValueChange,
    disabled,
    open,
    setOpen,
    triggerRef,
    placeholder,
  }

  return (
    <CompoundSelectContext.Provider value={contextValue}>
      <div className={clsx('w-full', className)}>
        {label && (
          <label className="label-base">
            {label}
          </label>
        )}
        {children}
        {error && (
          <p className="error-text" role="alert">
            {error}
          </p>
        )}
      </div>
    </CompoundSelectContext.Provider>
  )
}

interface SelectTriggerProps {
  children?: ReactNode
  className?: string
  'aria-label'?: string
}

function SelectTrigger({ children, className, 'aria-label': ariaLabel }: SelectTriggerProps) {
  const { value, open, setOpen, disabled, triggerRef, placeholder } = useCompoundSelectContext()

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape' || e.key === 'Tab') {
      setOpen(false)
    }
  }

  const handleClick = () => {
    if (!disabled) {
      setOpen(!open)
    }
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          ref={triggerRef}
          type="button"
          role="combobox"
          aria-expanded={open}
          aria-haspopup="listbox"
          aria-label={ariaLabel}
          disabled={disabled}
          onClick={handleClick}
          onKeyDown={handleKeyDown}
          className={clsx(
            'input-base w-full justify-between px-3 py-2 bg-white/80',
            'disabled:bg-slate-100 disabled:text-slate-400 disabled:cursor-not-allowed',
            className
          )}
        >
          <span className={clsx('truncate flex-1', value ? 'text-slate-900' : 'text-slate-500')}>
            {value || children || placeholder || 'Select...'}
          </span>
          {open ? <ChevronUp className="h-4 w-4 text-slate-500 ml-2 flex-shrink-0" /> : <ChevronDown className="h-4 w-4 text-slate-500 ml-2 flex-shrink-0" />}
        </button>
      </PopoverTrigger>
    </Popover>
  )
}

interface SelectValueProps {
  placeholder?: string
}

function SelectValue({ placeholder }: SelectValueProps) {
  // This is used as a child of SelectTrigger to show placeholder
  return <span className="text-slate-500">{placeholder}</span>
}

interface SelectContentProps {
  children: ReactNode
  className?: string
  position?: 'popper' | 'inline'
  sideOffset?: number
}

function SelectContent({ children, className = '', sideOffset = 4 }: SelectContentProps) {
  const { open } = useCompoundSelectContext()

  if (!open) return null

  return (
    <PopoverContent align="start" side="bottom" sideOffset={sideOffset} className={clsx('w-full max-h-60 overflow-y-auto', className)}>
      <div role="listbox" className="py-1">{children}</div>
    </PopoverContent>
  )
}

interface SelectItemProps {
  value: string
  disabled?: boolean
  children: ReactNode
  className?: string
}

function SelectItem({ value, disabled, children, className }: SelectItemProps) {
  const { value: currentValue, onValueChange, disabled: selectDisabled } = useCompoundSelectContext()
  const isSelected = currentValue === value
  const isDisabled = disabled || selectDisabled

  const handleClick = () => {
    if (!isDisabled) {
      onValueChange(value)
    }
  }

  return (
    <button
      role="option"
      aria-selected={isSelected}
      aria-disabled={isDisabled}
      disabled={isDisabled}
      type="button"
      onClick={handleClick}
      className={clsx(
        'w-full flex items-center gap-2 px-3 py-2 text-sm text-left outline-none',
        'hover:bg-white/50 focus:bg-white/50',
        isSelected ? 'bg-blue-50 text-blue-700' : 'text-slate-700',
        isDisabled ? 'opacity-50 cursor-not-allowed' : '',
        className
      )}
      data-value={value}
    >
      {children}
      {isSelected && <Check className="h-4 w-4 ml-auto text-blue-600" />}
    </button>
  )
}

interface SelectGroupProps {
  children: ReactNode
}

function SelectGroup({ children }: SelectGroupProps) {
  return <div>{children}</div>
}

interface SelectLabelProps {
  children: ReactNode
  className?: string
}

function SelectLabel({ children, className }: SelectLabelProps) {
  return <div className={clsx('px-3 py-2 text-xs font-medium text-slate-500 uppercase', className)}>{children}</div>
}

interface SelectSeparatorProps {
  className?: string
}

function SelectSeparator({ className }: SelectSeparatorProps) {
  return <hr className={clsx('my-1 border-inherit/50', className)} />
}

// Compound Select exports
export { SelectRoot, SelectTrigger, SelectValue, SelectContent, SelectItem, SelectGroup, SelectLabel, SelectSeparator }

// Native Select export
export { NativeSelect as Select }
export type { NativeSelectProps as SelectProps }