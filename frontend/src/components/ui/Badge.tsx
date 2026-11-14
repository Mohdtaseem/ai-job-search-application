import { HTMLAttributes, forwardRef } from 'react'
import { clsx } from 'clsx'

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'secondary' | 'success' | 'warning' | 'destructive' | 'outline' | 'primary' | 'purple' | 'orange' | 'blue' | 'green' | 'yellow' | 'red' | 'slate'
}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant = 'default', ...props }, ref) => {
    const variants = {
      default: 'badge-primary',
      primary: 'badge-primary',
      secondary: 'badge-gray',
      success: 'badge-green',
      warning: 'badge-yellow',
      destructive: 'badge-red',
      purple: 'badge-purple',
      orange: 'badge-orange',
      blue: 'badge-blue',
      green: 'badge-green',
      yellow: 'badge-yellow',
      red: 'badge-red',
      slate: 'badge-slate',
      outline: 'border border-inherit bg-transparent text-slate-600',
    }

    return (
      <span
        ref={ref}
        className={clsx('badge-base', variants[variant], className)}
        {...props}
      />
    )
  }
)

Badge.displayName = 'Badge'