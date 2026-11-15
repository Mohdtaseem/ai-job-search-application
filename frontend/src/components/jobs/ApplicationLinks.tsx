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
    if (/\s|\\|%(?![0-9a-fA-F]{2})/.test(url)) continue
    try {
      const authority = url.match(/^https:\/\/([^/?#]*)/i)?.[1]
      if (!authority || authority.endsWith(':')) continue
      const parsed = new URL(url)
      if (parsed.protocol !== 'https:' || parsed.username || parsed.password
        || (parsed.port !== '' && parsed.port !== '443') || parsed.hash) continue
      const hostname = parsed.hostname.toLowerCase()
      const linkedinHosts = new Set(['linkedin.com', 'www.linkedin.com', 'uk.linkedin.com'])
      const indeedHosts = new Set(['indeed.com', 'www.indeed.com', 'uk.indeed.com', 'ca.indeed.com'])
      const queryKeys = [...parsed.searchParams.keys()].map(key => key.toLowerCase())
      if (queryKeys.some(key => ['url', 'redirect', 'redirect_url', 'redirecturl', 'target', 'destination', 'dest', 'continue', 'next', 'return', 'return_to', 'returnurl'].includes(key))) continue
      const isLinkedIn = linkedinHosts.has(hostname)
        && /^\/jobs\/view\/\d+\/?$/i.test(parsed.pathname)
      const isIndeed = indeedHosts.has(hostname)
        && /^\/viewjob\/?$/i.test(parsed.pathname)
        && Boolean(parsed.searchParams.get('jk')?.trim())
      const provider = isLinkedIn
        ? 'LinkedIn'
        : isIndeed
          ? 'Indeed'
          : null
      if (provider) {
        for (const key of [...parsed.searchParams.keys()]) {
          if (key.toLowerCase().startsWith('utm_') || ['gclid', 'fbclid'].includes(key.toLowerCase())) parsed.searchParams.delete(key)
        }
        parsed.searchParams.sort()
        parsed.port = ''
        parsed.pathname = parsed.pathname.replace(/\/+$/, '') || '/'
        const normalizedUrl = parsed.toString()
        byUrl.set(normalizedUrl, { provider, url: normalizedUrl })
      }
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
