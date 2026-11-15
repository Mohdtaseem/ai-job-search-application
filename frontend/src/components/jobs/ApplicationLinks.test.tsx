import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ApplicationLinks } from './ApplicationLinks'

describe('ApplicationLinks', () => {
  it('renders LinkedIn and Indeed options separately with safe external link attributes', () => {
    render(<ApplicationLinks rawData={{ application_options: [
      { provider: 'Indeed', url: 'https://uk.indeed.com/viewjob?jk=123' },
      { provider: 'LinkedIn', url: 'https://www.linkedin.com/jobs/view/456' },
    ] }} />)

    const linkedin = screen.getByRole('link', { name: /apply on linkedin/i })
    const indeed = screen.getByRole('link', { name: /apply on indeed/i })
    expect(linkedin).toHaveAttribute('href', 'https://www.linkedin.com/jobs/view/456')
    expect(linkedin).toHaveAttribute('rel', 'noopener noreferrer')
    expect(indeed).toHaveAttribute('href', 'https://uk.indeed.com/viewjob?jk=123')
    expect(indeed).toHaveAttribute('target', '_blank')
  })

  it('renders only supported links and rejects lookalike and Google redirect URLs', () => {
    render(<ApplicationLinks rawData={{ application_options: [
      { provider: 'LinkedIn', url: 'https://linkedin.com.evil.example/jobs/123' },
      { provider: 'Indeed', url: 'https://www.google.com/goto?url=https://indeed.com/viewjob' },
      { provider: 'Other', url: 'https://glassdoor.com/job/123' },
      { provider: 'Indeed', url: 'https://indeed.com/viewjob?jk=valid' },
    ] }} />)

    expect(screen.getAllByRole('link')).toHaveLength(1)
    expect(screen.getByRole('link', { name: /apply on indeed/i })).toHaveAttribute('href', 'https://indeed.com/viewjob?jk=valid')
  })

  it('renders no application link when the job has no supported options', () => {
    const { container } = render(<ApplicationLinks rawData={{ application_options: [] }} />)
    expect(container.firstChild).toBeNull()
  })
})
