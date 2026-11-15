import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useAuthStore } from '../stores/authStore'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '../components/ui/Card'
import { AlertCircle } from 'lucide-react'

const loginSchema = z.object({
  email: z.string().email('Invalid email address'),
  password: z.string().min(1, 'Password is required'),
})

type LoginForm = z.infer<typeof loginSchema>

export function LoginPage() {
  const navigate = useNavigate()
  const { login } = useAuthStore()
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    if (window.sessionStorage.getItem('ai-job-search-session-expired') === '1') {
      window.sessionStorage.removeItem('ai-job-search-session-expired')
      setError('Your session expired. Please sign in again.')
    }
  }, [])

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: '',
      password: '',
    },
  })

  const onSubmit = async (data: LoginForm) => {
    setError(null)
    setIsLoading(true)

    try {
      await login(data.email, data.password)
      navigate('/')
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } })?.response?.status
      const hasResponse = Boolean((err as { response?: unknown })?.response)
      const message = status === 401
        ? 'Incorrect email or password. Please try again.'
        : status === 403
          ? 'This account cannot sign in. Please contact support.'
          : !hasResponse
            ? 'Could not connect to the sign-in service. Check your connection and try again.'
            : 'Sign-in is temporarily unavailable. Please try again later.'
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{
      background: 'var(--shell-gradient)',
      backgroundAttachment: 'fixed'
    }}>
      <Card variant="glass-panel" className="w-full max-w-md animate-scale-in">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl font-bold text-[var(--text-primary)]">Welcome back</CardTitle>
          <CardDescription>Sign in to your AI Job Search account</CardDescription>
        </CardHeader>

        <CardContent>
          {error && (
            <div className="mb-4 flex items-center gap-2 p-3 alert alert-red text-sm">
              <AlertCircle className="h-5 w-5 flex-shrink-0" style={{ color: 'inherit' }} />
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Input
              label="Email"
              type="email"
              placeholder="you@example.com"
              error={errors.email?.message}
              {...register('email')}
            />

            <Input
              label="Password"
              type="password"
              placeholder="••••••••"
              error={errors.password?.message}
              {...register('password')}
            />

            <div className="-mt-2 flex justify-end">
              <Link to="/forgot-password" className="text-sm font-medium underline-offset-2 hover:underline" style={{ color: 'var(--accent-blue)' }}>
                Forgot Password?
              </Link>
            </div>

            <Button type="submit" className="w-full" size="lg" loading={isLoading}>
              Sign in
            </Button>
          </form>
        </CardContent>

        <CardFooter className="flex justify-center">
          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
            Don't have an account?{' '}
            <Link to="/register" className="font-medium underline-offset-2 hover:underline" style={{ color: 'var(--accent-blue)' }}>
              Sign up
            </Link>
          </p>
        </CardFooter>
      </Card>
    </div>
  )
}
