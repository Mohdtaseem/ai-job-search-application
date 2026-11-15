import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, cleanup } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { JobsPage } from './JobsPage'

const mocks = vi.hoisted(() => ({
  apiGet: vi.fn(),
  pollTaskStatus: vi.fn(),
  discoverForProfile: vi.fn(),
  getSettings: vi.fn(),
  toastSuccess: vi.fn(),
  toastError: vi.fn(),
}))

vi.mock('../lib/api', () => ({
  api: { get: mocks.apiGet, post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  pollTaskStatus: mocks.pollTaskStatus,
  autoApplyApi: { getSettings: mocks.getSettings },
  jobSourcesApi: { discoverForProfile: mocks.discoverForProfile },
}))

vi.mock('react-hot-toast', () => ({
  toast: { success: mocks.toastSuccess, error: mocks.toastError, loading: vi.fn(), dismiss: vi.fn() },
}))

vi.mock('lucide-react', () => {
  const Icon = () => <svg aria-hidden="true" />
  return {
    Plus: Icon, Search: Icon, Brain: Icon, Trash2: Icon, Star: Icon, Loader2: Icon,
    Send: Icon, FileText: Icon, Filter: Icon, X: Icon, Sparkles: Icon, Upload: Icon,
  }
})

vi.mock('../components/ui/Button', () => ({
  Button: ({ children, onClick, disabled, loading, type, ...props }: any) => (
    <button type={type || 'button'} onClick={onClick} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {children}
    </button>
  ),
}))

vi.mock('../components/ui/Input', () => ({ Input: (props: any) => <input {...props} /> }))
vi.mock('../components/ui/Card', () => {
  const Wrapper = ({ children, ...props }: any) => <div {...props}>{children}</div>
  return {
    Card: Wrapper, CardHeader: Wrapper, CardTitle: Wrapper, CardDescription: Wrapper,
    CardContent: Wrapper, CardFooter: Wrapper,
  }
})
vi.mock('../components/ui/Badge', () => ({ Badge: ({ children }: any) => <span>{children}</span> }))
vi.mock('../components/jobs/ApplicationLinks', () => ({ ApplicationLinks: () => null }))
vi.mock('../components/ui/Select', () => ({ Select: (props: any) => <select {...props} /> }))

function renderPage() {
  return render(<MemoryRouter><JobsPage /></MemoryRouter>)
}

async function clickDiscoverWithResult(result: Record<string, unknown>) {
  mocks.pollTaskStatus.mockResolvedValueOnce({ status: 'finished', result })
  renderPage()
  const button = await screen.findByRole('button', { name: /Discover Jobs/i })
  fireEvent.click(button)
  await waitFor(() => expect(mocks.pollTaskStatus).toHaveBeenCalled())
}

describe('JobsPage Discover Jobs status', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.apiGet.mockResolvedValue({ data: [] })
    mocks.getSettings.mockResolvedValue({ data: { auto_apply_enabled: false } })
    mocks.discoverForProfile.mockResolvedValue({ data: { status: 'queued', job_id: 'task-1' } })
  })

  afterEach(cleanup)

  it('shows the no-results message instead of a zero-count success', async () => {
    await clickDiscoverWithResult({ status: 'no_results', jobs_discovered: 0, errors: [] })
    await waitFor(() => expect(mocks.toastError).toHaveBeenCalledWith(
      'No matching jobs found. Try a different job title or location.',
    ))
    expect(mocks.toastSuccess).not.toHaveBeenCalled()
  })

  it('distinguishes raw results that have no eligible application providers', async () => {
    await clickDiscoverWithResult({ status: 'no_eligible_jobs', jobs_discovered: 0, raw_results_count: 7 })
    await waitFor(() => expect(mocks.toastError).toHaveBeenCalledWith(
      'Jobs were found, but none had valid LinkedIn or Indeed application links.',
    ))
  })

  it('shows a friendly timeout message', async () => {
    await clickDiscoverWithResult({ status: 'error', errors: [{ type: 'timeout' }] })
    await waitFor(() => expect(mocks.toastError).toHaveBeenCalledWith('Job search timed out. Please try again.'))
  })

  it('hides provider details for API errors', async () => {
    await clickDiscoverWithResult({ status: 'error', errors: [{ type: 'authentication', message: 'private provider detail' }] })
    await waitFor(() => expect(mocks.toastError).toHaveBeenCalledWith(
      'Job search is temporarily unavailable. Please try again later.',
    ))
    expect(mocks.toastError).not.toHaveBeenCalledWith('private provider detail')
  })

  it('reports found and saved counts and notes partial results', async () => {
    await clickDiscoverWithResult({
      status: 'partial', jobs_discovered: 4, jobs_saved: 2, ranked_count: 2,
      errors: [{ type: 'timeout' }],
    })
    await waitFor(() => expect(mocks.toastSuccess).toHaveBeenCalledWith(
      'Found 4 new jobs; 2 matched your profile and 2 ranked. Some searches were unavailable, so results may be incomplete.',
    ))
  })

  it('keeps Discover disabled while the task is loading', async () => {
    let finishTask: (value: any) => void = () => undefined
    mocks.pollTaskStatus.mockReturnValueOnce(new Promise(resolve => { finishTask = resolve }))
    renderPage()
    const button = await screen.findByRole('button', { name: /Discover Jobs/i })
    fireEvent.click(button)
    await waitFor(() => expect(button).toBeDisabled())
    finishTask({ status: 'finished', result: { status: 'no_results', errors: [] } })
    await waitFor(() => expect(button).toBeEnabled())
  })
})
