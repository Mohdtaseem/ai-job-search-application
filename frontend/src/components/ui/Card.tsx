import { HTMLAttributes, forwardRef } from 'react'
import { clsx } from 'clsx'

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'glass' | 'glass-strong' | 'glass-subtle' | 'glass-panel' | 'glass-blue' | 'glass-purple' | 'glass-green' | 'glass-yellow' | 'glass-orange' | 'glass-red' | 'glass-slate' | 'gradient' | 'gradient-primary' | 'gradient-green' | 'gradient-purple' | 'gradient-yellow' | 'gradient-orange'
  hoverable?: boolean
}

export const Card = forwardRef<HTMLDivElement, CardProps>(
  ({ className, variant = 'glass', hoverable = false, children, ...props }, ref) => {
    const variantClasses = {
      default: 'bg-white border-gray-200 shadow-sm',
      glass: 'glass',
      'glass-strong': 'glass-strong',
      'glass-subtle': 'glass-subtle',
      'glass-panel': 'glass-panel',
      'glass-blue': 'glass-blue',
      'glass-purple': 'glass-purple',
      'glass-green': 'glass-green',
      'glass-yellow': 'glass-yellow',
      'glass-orange': 'glass-orange',
      'glass-red': 'glass-red',
      'glass-slate': 'glass-slate',
      gradient: 'glass-gradient',
      'gradient-primary': 'glass-gradient-primary',
      'gradient-green': 'glass-gradient-green',
      'gradient-purple': 'glass-gradient-purple',
      'gradient-yellow': 'glass-gradient-yellow',
      'gradient-orange': 'glass-gradient-orange',
    }

    const hoverClasses = hoverable
      ? 'transition-all duration-200 hover:glass-hover hover:shadow-lg'
      : 'transition-all duration-200'

    return (
      <div
        ref={ref}
        className={clsx(
          'rounded-2xl border',
          variantClasses[variant],
          hoverClasses,
          className
        )}
        {...props}
      >
        {children}
      </div>
    )
  }
)

Card.displayName = 'Card'

export const CardHeader = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, children, ...props }, ref) => (
    <div
      ref={ref}
      className={clsx('px-6 py-4 border-b border-inherit', className)}
      {...props}
    >
      {children}
    </div>
  )
)

CardHeader.displayName = 'CardHeader'

export const CardTitle = ({ className, children }: { className?: string; children: React.ReactNode }) => (
  <h3 className={clsx('text-lg font-semibold text-slate-900', className)}>{children}</h3>
)

export const CardDescription = ({ className, children }: { className?: string; children: React.ReactNode }) => (
  <p className={clsx('text-sm text-slate-500 mt-1', className)}>{children}</p>
)

export const CardContent = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, children, ...props }, ref) => (
    <div ref={ref} className={clsx('px-6 py-4', className)} {...props}>
      {children}
    </div>
  )
)

CardContent.displayName = 'CardContent'

export const CardFooter = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, children, ...props }, ref) => (
    <div
      ref={ref}
      className={clsx('px-6 py-4 border-t border-inherit bg-white/30 backdrop-blur-sm rounded-b-2xl', className)}
      {...props}
    >
      {children}
    </div>
  )
)

CardFooter.displayName = 'CardFooter'