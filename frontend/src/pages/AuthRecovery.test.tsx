import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const mocks = vi.hoisted(() => ({
  post: vi.fn(),
  login: vi.fn(),
}))

vi.mock('../lib/api', () => ({ api: { post: mocks.post } }))
vi.mock('../stores/authStore', () => ({ useAuthStore: () => ({ login: mocks.login }) }))

import { ForgotPasswordPage } from './ForgotPasswordPage'
import { ResetPasswordPage } from './ResetPasswordPage'
import { LoginPage } from './LoginPage'

function renderPage(ui: React.ReactNode, initialEntry = '/') {
  return render(<MemoryRouter initialEntries={[initialEntry]}>{ui}</MemoryRouter>)
}

describe('authentication recovery pages', () => {
  beforeEach(() => {
    mocks.post.mockReset()
    mocks.login.mockReset()
    window.sessionStorage.clear()
    window.history.replaceState(null, '', '/')
  })

  afterEach(cleanup)

  it('renders the forgot-password form and gives a neutral confirmation', async () => {
    mocks.post.mockResolvedValue({ status: 202 })
    renderPage(<ForgotPasswordPage />)

    expect(screen.getByRole('heading', { name: 'Forgot password?' })).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'person@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByRole('status')).toHaveTextContent('If an account exists for that email')
    expect(mocks.post).toHaveBeenCalledWith('/auth/password-reset/request', { email: 'person@example.com' })
  })

  it('validates matching passwords and submits a reset token', async () => {
    mocks.post.mockResolvedValue({ data: { message: 'ok' } })
    window.history.replaceState(null, '', '/reset-password#token=sample-reset-token-value')
    renderPage(<ResetPasswordPage />, '/reset-password')

    expect(screen.getByRole('heading', { name: 'Reset password' })).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'a-secure-password' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'a-secure-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Password reset successfully')
    expect(mocks.post).toHaveBeenCalledWith('/auth/password-reset/confirm', {
      token: 'sample-reset-token-value',
      new_password: 'a-secure-password',
    })
  })

  it('shows a clear error when the reset link has no token', () => {
    renderPage(<ResetPasswordPage />, '/reset-password')
    expect(screen.getByRole('alert')).toHaveTextContent('This reset link is missing or invalid')
  })

  it('shows the friendly wrong-password message and keeps the forgot-password link visible', async () => {
    mocks.login.mockRejectedValue({ response: { status: 401 }, message: '401 Unauthorized' })
    renderPage(<LoginPage />)

    expect(screen.getByRole('link', { name: 'Forgot Password?' })).toHaveAttribute('href', '/forgot-password')
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'person@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => expect(screen.getByText('Incorrect email or password. Please try again.')).toBeInTheDocument())
    expect(screen.queryByText('401 Unauthorized')).not.toBeInTheDocument()
  })
})
