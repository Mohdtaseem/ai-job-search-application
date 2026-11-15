import { ExternalLink } from 'lucide-react'

interface ApplicationLink {
  provider: 'LinkedIn' | 'Indeed'
  url: string
}

interface ApplicationLinksProps {
  rawData?: Record<string, unknown>
  compact?: boolean
}

function getApplicationLinks(rawData?: Record<string, unknown>): ApplicationLink[] {
  const storedOptions = rawData?.application_options
  if (!Array.isArray(storedOptions)) return []

  const byUrl = new Map<string, ApplicationLink>()
  for (const option of storedOptions) {
    if (!option || typeof option !== 'object') continue
    const url = (option as { url?: unknown }).url
    if (typeof url !== 'string') continue
    try {
      const parsed = new URL(url)
      if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password) continue
      const hostname = parsed.hostname.toLowerCase().replace(/\.$/, '')
      const isLinkedIn = (hostname === 'linkedin.com' || hostname.endsWith('.linkedin.com'))
        && /^\/jobs\/view(?:\/|$)/i.test(parsed.pathname)
      const isIndeed = (hostname === 'indeed.com' || hostname.endsWith('.indeed.com'))
        && /^\/(?:viewjob|rc\/clk|pagead\/clk)(?:\/|$)/i.test(parsed.pathname)
      const provider = isLinkedIn
        ? 'LinkedIn'
        : isIndeed
          ? 'Indeed'
          : null
      if (provider) byUrl.set(url, { provider, url })
    } catch {
      // Ignore malformed and non-provider links from older stored records.
    }
  }
  return [...byUrl.values()].sort((a, b) => (a.provider === 'LinkedIn' ? -1 : 0) - (b.provider === 'LinkedIn' ? -1 : 0))
}

export function ApplicationLinks({ rawData, compact = false }: ApplicationLinksProps) {
  const links = getApplicationLinks(rawData)
  if (!links.length) return null

  return (
    <div className={`flex flex-wrap gap-2 ${compact ? 'mt-3' : ''}`} aria-label="Supported application links">
      {links.map(({ provider, url }) => (
        <a
          key={`${provider}:${url}`}
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-lg border px-3 py-2 text-sm font-medium transition-colors hover:opacity-80"
          style={{ color: 'var(--accent-blue)', borderColor: 'var(--glass-border)' }}
        >
          Apply on {provider} <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
        </a>
      ))}
    </div>
  )
}
