import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '../components/ui/Card'
import { AlertCircle, CheckCircle2 } from 'lucide-react'

const resetSchema = z.object({
  password: z.string().min(8, 'Password must be at least 8 characters').max(128, 'Password must be 128 characters or fewer'),
  confirmPassword: z.string().min(1, 'Please confirm your password'),
}).refine((values) => values.password === values.confirmPassword, {
  message: 'Passwords do not match',
  path: ['confirmPassword'],
})
type ResetForm = z.infer<typeof resetSchema>

export function ResetPasswordPage() {
  const [token] = useState(() => new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token') || '')
  const [isLoading, setIsLoading] = useState(false)
  const [completed, setCompleted] = useState(false)
  const [error, setError] = useState<string | null>(() => token ? null : 'This reset link is missing or invalid. Request a new password reset link.')
  const { register, handleSubmit, formState: { errors } } = useForm<ResetForm>({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: '', confirmPassword: '' },
  })

  useEffect(() => {
    if (token) window.history.replaceState(window.history.state, '', window.location.pathname)
  }, [token])

  const onSubmit = async (data: ResetForm) => {
    if (!token) {
      setError('This reset link is missing or invalid. Request a new password reset link.')
      return
    }
    setIsLoading(true)
    setError(null)
    try {
      await api.post('/auth/password-reset/confirm', { token, new_password: data.password })
      setCompleted(true)
    } catch (cause: unknown) {
      const status = (cause as { response?: { status?: number } })?.response?.status
      setError(status === 400
        ? 'This reset link is invalid or expired. Request a new one and try again.'
        : status === 429
          ? 'Too many attempts. Please wait a little and try again.'
          : status == null
            ? 'Could not connect to the password reset service. Check your connection and try again.'
            : 'Password reset is temporarily unavailable. Please try again later.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{ background: 'var(--shell-gradient)', backgroundAttachment: 'fixed' }}>
      <Card variant="glass-panel" className="w-full max-w-md animate-scale-in">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl font-bold text-[var(--text-primary)]">Reset password</CardTitle>
          <CardDescription>Choose a new password for your account.</CardDescription>
        </CardHeader>
        <CardContent>
          {completed ? (
            <div role="status" className="flex items-start gap-3 rounded-xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
              <p>Password reset successfully. Sign in with your new password.</p>
            </div>
          ) : (
            <>
              {error && <div role="alert" className="mb-4 flex items-center gap-2 p-3 alert alert-red text-sm"><AlertCircle className="h-5 w-5 shrink-0" />{error}</div>}
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                <Input label="New password" type="password" autoComplete="new-password" error={errors.password?.message} {...register('password')} />
                <Input label="Confirm new password" type="password" autoComplete="new-password" error={errors.confirmPassword?.message} {...register('confirmPassword')} />
                <Button type="submit" className="w-full" size="lg" loading={isLoading} disabled={!token}>Reset password</Button>
              </form>
            </>
          )}
        </CardContent>
        <CardFooter className="justify-center">
          <Link to="/login" className="text-sm font-medium underline-offset-2 hover:underline" style={{ color: 'var(--accent-blue)' }}>Back to login</Link>
        </CardFooter>
      </Card>
    </div>
  )
}
