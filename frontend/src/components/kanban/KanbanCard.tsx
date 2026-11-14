import { useState } from 'react'
import { ExternalLink, FileText, Send, Calendar, AlertCircle, MoreVertical } from 'lucide-react'
import { Button } from '../ui/Button'
import { Card, CardContent } from '../ui/Card'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '../ui/DropdownMenu'
import { Badge } from '../ui/Badge'
import { format } from 'date-fns'
import { clsx } from 'clsx'
import type { Application, SavedJob } from '../../types'

interface KanbanCardProps {
  application: Application
  savedJob?: SavedJob
  onDragStart: (e: React.DragEvent, appId: string) => void
  onDragEnd: (e: React.DragEvent) => void
  onStatusChange: (appId: string, newStatus: Application['status']) => void
  onGenerateDocs: (appId: string) => void
  onSubmit: (appId: string) => void
  onViewDetails: (appId: string) => void
}

const statusColors: Record<Application['status'], {
  border: string;
  bg: string;
  text: string;
}> = {
  draft: {
    border: 'border-[var(--accent-slate-border)]',
    bg: 'bg-[var(--accent-slate-bg)]',
    text: 'text-[var(--accent-slate)]'
  },
  ready_to_send: {
    border: 'border-[var(--accent-blue-border)]',
    bg: 'bg-[var(--accent-blue-bg)]',
    text: 'text-[var(--accent-blue)]'
  },
  submitted: {
    border: 'border-[var(--accent-green-border)]',
    bg: 'bg-[var(--accent-green-bg)]',
    text: 'text-[var(--accent-green)]'
  },
  interview: {
    border: 'border-[var(--accent-purple-border)]',
    bg: 'bg-[var(--accent-purple-bg)]',
    text: 'text-[var(--accent-purple)]'
  },
  offer: {
    border: 'border-[var(--accent-yellow-border)]',
    bg: 'bg-[var(--accent-yellow-bg)]',
    text: 'text-[var(--accent-yellow)]'
  },
  rejected: {
    border: 'border-[var(--accent-red-border)]',
    bg: 'bg-[var(--accent-red-bg)]',
    text: 'text-[var(--accent-red)]'
  },
  withdrawn: {
    border: 'border-[var(--accent-slate-border)]',
    bg: 'bg-[var(--accent-slate-bg)]',
    text: 'text-[var(--accent-slate)]'
  },
}

const statusActions: Record<Application['status'], Array<{ label: string; icon: React.ElementType; action: 'docs' | 'submit' | 'interview' | 'followup' | 'withdraw' }>> = {
  draft: [
    { label: 'Generate Documents', icon: FileText, action: 'docs' },
    { label: 'Mark Ready to Send', icon: Send, action: 'submit' },
  ],
  ready_to_send: [
    { label: 'Generate Documents', icon: FileText, action: 'docs' },
    { label: 'Submit Application', icon: Send, action: 'submit' },
  ],
  submitted: [
    { label: 'Schedule Interview', icon: Calendar, action: 'interview' },
    { label: 'Send Follow-up', icon: AlertCircle, action: 'followup' },
  ],
  interview: [
    { label: 'Schedule Next Round', icon: Calendar, action: 'interview' },
    { label: 'Send Follow-up', icon: AlertCircle, action: 'followup' },
  ],
  offer: [
    { label: 'Send Follow-up', icon: AlertCircle, action: 'followup' },
  ],
  rejected: [],
  withdrawn: [],
}

export function KanbanCard({
  application,
  savedJob,
  onDragStart,
  onDragEnd,
  onStatusChange,
  onGenerateDocs,
  onSubmit,
  onViewDetails,
}: KanbanCardProps) {
  const [showMenu, setShowMenu] = useState(false)

  const handleAction = (action: string) => {
    switch (action) {
      case 'docs':
        onGenerateDocs(application.id)
        break
      case 'submit':
        onSubmit(application.id)
        break
      case 'interview':
        // Navigate to detail page to schedule interview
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

  const matchScore = savedJob?.overall_score ?? null
  const verdict = savedJob?.verdict ?? null

  const getVerdictBadgeVariant = (verdict: string | null) => {
    const variants: Record<string, 'blue' | 'green' | 'yellow' | 'red' | 'slate'> = {
      strong_match: 'green',
      good_match: 'blue',
      weak_match: 'yellow',
      mismatch: 'red',
    }
    return variants[verdict || ''] || 'slate'
  }

  const statusStyle = statusColors[application.status]

  return (
    <Card
      variant="glass-panel"
      hoverable
      className={clsx(
        'relative cursor-grab active:cursor-grabbing',
        'border-l-4',
        statusStyle.border
      )}
      draggable
      onDragStart={(e) => onDragStart(e, application.id)}
      onDragEnd={onDragEnd}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault()
        // Status change handled by column drop
      }}
    >
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0 break-words">
            <h4 className="font-semibold truncate pr-8" style={{ color: 'var(--text-primary)' }}>
              {application.job?.title || 'Unknown Position'}
            </h4>
            <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>
              {application.job?.company || 'Unknown Company'}
            </p>

            {matchScore !== null && (
              <div className="mt-2 flex items-center gap-2">
                <Badge variant="slate" className="text-xs font-medium">
                  {matchScore}%
                </Badge>
                {verdict && (
                  <Badge variant={getVerdictBadgeVariant(verdict)} className="text-xs">
                    {verdict.replace('_', ' ')}
                  </Badge>
                )}
              </div>
            )}

            {application.applied_at && (
              <p className="mt-2 text-xs" style={{ color: 'var(--text-muted)' }}>
                Applied: {format(new Date(application.applied_at), 'MMM d, yyyy')}
              </p>
            )}

            {application.interview_date && (
              <p className="mt-1 text-xs flex items-center gap-1" style={{ color: 'var(--accent-purple)' }}>
                <Calendar className="h-3 w-3" style={{ color: 'inherit' }} />
                Interview: {format(new Date(application.interview_date), 'MMM d, yyyy HH:mm')}
              </p>
            )}

            {application.notes && (
              <p className="mt-2 text-xs break-words p-2 rounded-lg" style={{
                color: 'var(--text-secondary)',
                background: 'var(--glass-white)'
              }}>
                {application.notes}
              </p>
            )}
          </div>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                className="p-1.5 rounded-lg transition-colors flex-shrink-0"
                style={{
                  color: 'var(--text-tertiary)',
                  background: 'transparent'
                }}
                onClick={() => setShowMenu(!showMenu)}
              >
                <MoreVertical className="h-4 w-4" style={{ color: 'inherit' }} />
              </button>
            </DropdownMenuTrigger>
            {showMenu && (
              <DropdownMenuContent align="end" className="min-w-[160px]">
                <DropdownMenuItem onClick={() => { onViewDetails(application.id); setShowMenu(false); }}>
                  <ExternalLink className="h-4 w-4 mr-2" /> View Details
                </DropdownMenuItem>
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

        {/* Quick action buttons for current status */}
        {statusActions[application.status].length > 0 && (
          <div className="mt-3 pt-3 border-t border-white/40 flex flex-wrap gap-2">
            {statusActions[application.status].map(({ label, icon: Icon, action }) => (
              <Button
                key={action}
                variant="ghost"
                size="sm"
                className="action-btn text-xs flex-1 min-w-0 justify-center gap-1"
                onClick={() => handleAction(action)}
              >
                <Icon className="h-3 w-3" />
                <span className="truncate">{label}</span>
              </Button>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}