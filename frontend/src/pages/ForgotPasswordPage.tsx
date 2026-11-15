import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '../components/ui/Card'
import { AlertCircle, CheckCircle2 } from 'lucide-react'

const requestSchema = z.object({ email: z.string().email('Enter a valid email address') })
type RequestForm = z.infer<typeof requestSchema>

export function ForgotPasswordPage() {
  const [isLoading, setIsLoading] = useState(false)
  const [confirmation, setConfirmation] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, formState: { errors } } = useForm<RequestForm>({
    resolver: zodResolver(requestSchema),
    defaultValues: { email: '' },
  })

  const onSubmit = async (data: RequestForm) => {
    setIsLoading(true)
    setError(null)
    try {
      await api.post('/auth/password-reset/request', data)
      setConfirmation(true)
    } catch (cause: unknown) {
      const status = (cause as { response?: { status?: number } })?.response?.status
      setError(status === 503
        ? 'Password reset email is temporarily unavailable. Please contact support.'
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
          <CardTitle className="text-2xl font-bold text-[var(--text-primary)]">Forgot password?</CardTitle>
          <CardDescription>Enter your account email and we’ll send a reset link if an account exists.</CardDescription>
        </CardHeader>
        <CardContent>
          {confirmation ? (
            <div role="status" className="flex items-start gap-3 rounded-xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
              <p>If an account exists for that email, password reset instructions will be sent shortly.</p>
            </div>
          ) : (
            <>
              {error && <div role="alert" className="mb-4 flex items-center gap-2 p-3 alert alert-red text-sm"><AlertCircle className="h-5 w-5 shrink-0" />{error}</div>}
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                <Input label="Email" type="email" autoComplete="email" placeholder="you@example.com" error={errors.email?.message} {...register('email')} />
                <Button type="submit" className="w-full" size="lg" loading={isLoading}>Send reset link</Button>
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
