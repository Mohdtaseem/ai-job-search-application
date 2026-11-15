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

  it('rejects insecure, redirected, nonstandard-port, and unsupported-host links', () => {
    render(<ApplicationLinks rawData={{ application_options: [
      { url: 'http://linkedin.com/jobs/view/1' },
      { url: 'https://linkedin.com:444/jobs/view/2' },
      { url: 'https://indeed.com/rc/clk?jk=3' },
      { url: 'https://indeed.com/pagead/clk?jk=4' },
      { url: 'https://staging.linkedin.com/jobs/view/5' },
      { url: 'https://au.indeed.com/viewjob?jk=6' },
      { url: 'https://indeed.com.evil.example/viewjob?jk=7' },
      { url: 'https://user:pass@indeed.com/viewjob?jk=8' },
      { url: 'https://www.google.com/url?q=https://linkedin.com/jobs/view/9' },
      { url: 'https://linkedin.com:/jobs/view/10' },
      { url: 'https://indeed.com/viewjob?jk=%ZZ' },
    ] }} />)

    expect(screen.queryAllByRole('link')).toHaveLength(0)
  })

  it('accepts HTTPS port 443, preserves job identifiers, and normalizes duplicates', () => {
    render(<ApplicationLinks rawData={{ application_options: [
      { url: 'https://www.linkedin.com:443/jobs/view/123/?utm_source=serp&position=1' },
      { url: 'https://www.linkedin.com/jobs/view/123?position=1' },
      { url: 'https://uk.indeed.com/viewjob?from=serp&jk=job-456' },
    ] }} />)

    const links = screen.getAllByRole('link')
    expect(links).toHaveLength(2)
    expect(links[0]).toHaveAttribute('href', 'https://www.linkedin.com/jobs/view/123?position=1')
    expect(links[1]).toHaveAttribute('href', 'https://uk.indeed.com/viewjob?from=serp&jk=job-456')
  })
})
