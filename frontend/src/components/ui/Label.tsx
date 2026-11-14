import { LabelHTMLAttributes, forwardRef } from 'react'
import { clsx } from 'clsx'

export interface LabelProps extends LabelHTMLAttributes<HTMLLabelElement> {}

export const Label = forwardRef<HTMLLabelElement, LabelProps>(
  ({ className, ...props }, ref) => {
    return (
      <label
        ref={ref}
        className={clsx('label-base', className)}
        {...props}
      />
    )
  }
)

Label.displayName = 'Label'