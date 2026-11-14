import { HTMLAttributes, forwardRef } from 'react'
import { clsx } from 'clsx'

export interface SeparatorProps extends HTMLAttributes<HTMLHRElement> {
  orientation?: 'horizontal' | 'vertical'
}

export const Separator = forwardRef<HTMLHRElement, SeparatorProps>(
  ({ className, orientation = 'horizontal', ...props }, ref) => {
    return (
      <hr
        ref={ref}
        className={clsx(
          'border-inherit/50',
          orientation === 'horizontal' ? 'my-4' : 'mx-4 h-4 w-px',
          className
        )}
        role="separator"
        {...props}
      />
    )
  }
)

Separator.displayName = 'Separator'