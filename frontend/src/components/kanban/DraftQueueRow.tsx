import { useState, useRef, forwardRef, useImperativeHandle } from 'react'
import { ChevronRight, FileText, Send, MoreVertical, Calendar, AlertCircle } from 'lucide-react'
import { Card } from '../ui/Card'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { Badge } from '../ui/Badge'
import { clsx } from 'clsx'
import { format } from 'date-fns'
import type { Application, SavedJob } from '../../types'

interface DraftQueueRowProps {
  application: Application
  savedJob?: SavedJob
  index: number
  total: number
  onNavigateNext: () => void
  onNavigatePrev: () => void
  onDragStart: (e: React.DragEvent, appId: string) => void
  onDragEnd: (e: React.DragEvent) => void
  onGenerateDocs: (appId: string) => void
  onSubmit: (appId: string) => void
  onViewDetails: (appId: string) => void
  onStatusChange: (appId: string, newStatus: Application['status']) => void
}

export interface DraftQueueRowRef {
  scrollIntoView: () => void
  focus: () => void
}

const getVerdictBadgeVariant = (verdict: string | null) => {
  const variants: Record<string, 'blue' | 'green' | 'yellow' | 'red' | 'slate'> = {
    strong_match: 'green',
    good_match: 'blue',
    weak_match: 'yellow',
    mismatch: 'red',
  }
  return variants[verdict || ''] || 'slate'
}

export const DraftQueueRow = forwardRef<DraftQueueRowRef, DraftQueueRowProps>(
  (
    {
      application,
      savedJob,
      index,
      total,
      onNavigateNext,
      onNavigatePrev,
      onDragStart,
      onDragEnd,
      onGenerateDocs,
      onSubmit,
      onViewDetails,
      onStatusChange,
    },
    ref
  ) => {
    const [showMenu, setShowMenu] = useState(false)
    const rowRef = useRef<HTMLDivElement>(null)

    useImperativeHandle(ref, () => ({
      scrollIntoView: () => {
        rowRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      },
      focus: () => {
        rowRef.current?.focus()
      },
    }))

    const matchScore = savedJob?.overall_score ?? null
    const verdict = savedJob?.verdict ?? null

    const handleAction = (action: string) => {
      switch (action) {
        case 'docs':
          onGenerateDocs(application.id)
          break
        case 'submit':
          onSubmit(application.id)
          break
        case 'interview':
          onViewDetails(application.id)
          break
        case 'followup':
          onViewDetails(application.id)
          break
        case 'withdraw':
          if (confirm('Mark this application as withdrawn?')) {
            onStatusChange(application.id, 'withdrawn')
          }
          break
      }
      setShowMenu(false)
    }

    return (
      <Card
        ref={rowRef}
        variant="glass-subtle"
        hoverable
        tabIndex={0}
        className={clsx(
          'draft-queue-row',
          'border-l-4 border-[var(--accent-slate-border)]',
          'relative cursor-grab active:cursor-grabbing',
          'transition-all duration-150',
          'focus:outline-none focus:ring-2 focus:ring-[var(--accent-blue)] focus:ring-offset-2'
        )}
        draggable
        onDragStart={(e) => onDragStart(e, application.id)}
        onDragEnd={onDragEnd}
        onDragOver={(e) => e.preventDefault()}
      >
        <div className="draft-row-inner">
          {/* Left: Job title and company */}
          <div className="draft-row-main min-w-0">
            <h4 className="font-medium truncate" style={{ color: 'var(--text-primary)' }}>
              {application.job?.title || 'Unknown Position'}
            </h4>
            <span className="text-sm truncate block" style={{ color: 'var(--text-tertiary)' }}>
              {application.job?.company || 'Unknown Company'}
            </span>
          </div>

          {/* Middle: Match score, fit badge, applied date - compact, single line */}
          <div className="draft-row-meta flex items-center gap-2 flex-shrink-0 whitespace-nowrap">
            {matchScore !== null && (
              <Badge variant="slate" className="text-xs font-medium px-2 py-0.5">
                {matchScore}%
              </Badge>
            )}
            {verdict && (
              <Badge variant={getVerdictBadgeVariant(verdict)} className="text-xs px-2 py-0.5">
                {verdict.replace('_', ' ')}
              </Badge>
            )}
            {application.applied_at && (
              <span className="text-xs text-[var(--text-muted)] flex items-center gap-1 whitespace-nowrap">
                <Calendar className="h-3 w-3 flex-shrink-0" style={{ color: 'inherit' }} />
                <span>{format(new Date(application.applied_at), 'MMM d, yyyy')}</span>
              </span>
            )}
          </div>

          {/* Right: Navigation chevron + Three-dot menu */}
          <div className="draft-row-actions flex items-center gap-1.5 flex-shrink-0">
            {/* Navigation chevrons */}
            <div className="flex items-center gap-1">
              {index > 0 && (
                <button
                  type="button"
                  onClick={onNavigatePrev}
                  className="nav-chevron p-1.5 rounded-lg transition-colors flex-shrink-0"
                  style={{
                    color: 'var(--text-tertiary)',
                    background: 'transparent'
                  }}
                  aria-label="Previous job"
                  title="Previous job"
                >
                  <ChevronRight className="h-4 w-4 rotate-180" style={{ color: 'inherit' }} />
                </button>
              )}
              {index < total - 1 && (
                <button
                  type="button"
                  onClick={onNavigateNext}
                  className="nav-chevron p-1.5 rounded-lg transition-colors flex-shrink-0"
                  style={{
                    color: 'var(--accent-blue)',
                    background: 'transparent'
                  }}
                  aria-label="Next job"
                  title="Next job"
                >
                  <ChevronRight className="h-4 w-4" style={{ color: 'inherit' }} />
                </button>
              )}
            </div>

            {/* Three-dot menu */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  className="p-1.5 rounded-lg transition-colors flex-shrink-0"
                  style={{
                    color: 'var(--text-tertiary)',
                    background: 'transparent'
                  }}
                  onClick={() => setShowMenu(!showMenu)}
                  aria-label="More actions"
                >
                  <MoreVertical className="h-4 w-4" style={{ color: 'inherit' }} />
                </button>
              </DropdownMenuTrigger>
              {showMenu && (
                <DropdownMenuContent align="end" className="min-w-[160px]">
                  <DropdownMenuItem onClick={() => { onViewDetails(application.id); setShowMenu(false); }}>
                    <ChevronRight className="h-4 w-4 mr-2" /> View Details
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => { handleAction('docs'); }} disabled={!['draft', 'ready_to_send'].includes(application.status)}>
                    <FileText className="h-4 w-4 mr-2" /> Generate Documents
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => { handleAction('submit'); }} disabled={application.status !== 'ready_to_send'}>
                    <Send className="h-4 w-4 mr-2" /> Submit Application
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => { handleAction('interview'); }} disabled={!['submitted', 'interview'].includes(application.status)}>
                    <Calendar className="h-4 w-4 mr-2" /> Schedule Interview
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => { handleAction('followup'); }} disabled={!['submitted', 'interview', 'offer'].includes(application.status)}>
                    <AlertCircle className="h-4 w-4 mr-2" /> Log Follow-up
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => { handleAction('withdraw'); }} className="text-red-600" disabled={['rejected', 'withdrawn'].includes(application.status)}>
                    Mark Withdrawn
                  </DropdownMenuItem>
                </DropdownMenuContent>
              )}
            </DropdownMenu>
          </div>
        </div>
      </Card>
    )
  }
)

DraftQueueRow.displayName = 'DraftQueueRow'