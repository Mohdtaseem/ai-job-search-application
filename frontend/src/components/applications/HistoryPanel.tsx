import { useState, useEffect, useCallback } from 'react'
import { History, ArrowUpDown, Loader2, Database, Edit2, FileText, Send, Calendar, User, Bell, CheckCircle, Sparkles } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/Select'
import { Button } from '../ui/Button'
import { format, formatDistanceToNow, parseISO } from 'date-fns'
import { toast } from 'react-hot-toast'
import { enhancedApplicationsApi } from '../../lib/api'
import type { ApplicationHistory, HistoryActionType } from '../../types'

interface HistoryPanelProps {
  applicationId: string
}

const ACTION_TYPES: { value: HistoryActionType; label: string; icon: React.ElementType; color: string }[] = [
  { value: 'status_change', label: 'Status Change', icon: ArrowUpDown, color: 'text-blue-500 bg-blue-100' },
  { value: 'note_added', label: 'Note Added', icon: Edit2, color: 'text-green-500 bg-green-100' },
  { value: 'note_updated', label: 'Note Updated', icon: Edit2, color: 'text-emerald-500 bg-emerald-100' },
  { value: 'document_generated', label: 'Document Generated', icon: FileText, color: 'text-purple-500 bg-purple-100' },
  { value: 'document_submitted', label: 'Document Submitted', icon: Send, color: 'text-indigo-500 bg-indigo-100' },
  { value: 'interview_scheduled', label: 'Interview Scheduled', icon: Calendar, color: 'text-pink-500 bg-pink-100' },
  { value: 'contact_added', label: 'Contact Added', icon: User, color: 'text-orange-500 bg-orange-100' },
  { value: 'contact_updated', label: 'Contact Updated', icon: User, color: 'text-amber-500 bg-amber-100' },
  { value: 'reminder_created', label: 'Reminder Created', icon: Bell, color: 'text-cyan-500 bg-cyan-100' },
  { value: 'reminder_completed', label: 'Reminder Completed', icon: CheckCircle, color: 'text-teal-500 bg-teal-100' },
  { value: 'checklist_item_toggled', label: 'Checklist Toggled', icon: CheckCircle, color: 'text-lime-500 bg-lime-100' },
  { value: 'research_updated', label: 'Research Updated', icon: Sparkles, color: 'text-violet-500 bg-violet-100' },
  { value: 'custom', label: 'Custom', icon: Database, color: 'text-gray-500 bg-gray-100' },
]

const getActionInfo = (action: HistoryActionType) => {
  return ACTION_TYPES.find(a => a.value === action) || ACTION_TYPES[ACTION_TYPES.length - 1]
}

export function HistoryPanel({ applicationId }: HistoryPanelProps) {
  const [history, setHistory] = useState<ApplicationHistory[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(true)
  const [offset, setOffset] = useState(0)
  const [actionFilter, setActionFilter] = useState<HistoryActionType | 'all'>('all')
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc')
  const LIMIT = 20

  const loadHistory = useCallback(async (reset = false) => {
    if (reset) {
      setOffset(0)
      setHistory([])
      setHasMore(true)
    } else {
      setLoadingMore(true)
    }

    try {
      const actionType = actionFilter !== 'all' ? actionFilter : undefined
      const response = await enhancedApplicationsApi.getHistory(applicationId, {
        limit: LIMIT,
        offset,
        action_type: actionType,
      })
      const newHistory = response.data

      if (reset) {
        setHistory(newHistory)
      } else {
        setHistory(prev => [...prev, ...newHistory])
      }

      setHasMore(newHistory.length === LIMIT)
      setOffset(prev => prev + newHistory.length)
    } catch (error) {
      console.error('Failed to load history:', error)
      toast.error('Failed to load history')
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }, [applicationId, actionFilter, offset])

  useEffect(() => {
    loadHistory(true)
  }, [applicationId, actionFilter])

  const handleLoadMore = () => {
    if (!loadingMore && hasMore) {
      loadHistory(false)
    }
  }

  if (loading && history.length === 0) {
    return (
      <Card>
        <CardContent className="p-8">
          <div className="flex items-center justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <History className="h-5 w-5 text-primary-500" />
              Application History
            </CardTitle>
            <CardDescription>
              {history.length} event{history.length !== 1 ? 's' : ''} • Full audit trail
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Select value={sortOrder} onValueChange={v => { setSortOrder(v as 'desc' | 'asc'); loadHistory(true); }}>
              <SelectTrigger className="w-[140px]">
                <SelectValue placeholder="Newest first" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="desc">Newest First</SelectItem>
                <SelectItem value="asc">Oldest First</SelectItem>
              </SelectContent>
            </Select>
            <Select value={actionFilter} onValueChange={v => { setActionFilter(v as HistoryActionType | 'all'); loadHistory(true); }}>
              <SelectTrigger className="w-[160px]">
                <SelectValue placeholder="All actions" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Actions</SelectItem>
                {ACTION_TYPES.map(a => (
                  <SelectItem key={a.value} value={a.value}>
                    <div className="flex items-center gap-2">
                      <a.icon className={`h-4 w-4 ${a.color}`} />
                      {a.label}
                    </div>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-y-auto p-0">
        {history.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <History className="h-12 w-12 mx-auto mb-4 text-gray-300" />
            <p className="mb-2">No history yet</p>
            <p className="text-sm">Changes to this application will appear here</p>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {history.map((entry, index) => (
              <HistoryEntryCard
                key={entry.id}
                entry={entry}
                index={index}
                sortOrder={sortOrder}
              />
            ))}

            {hasMore && (
              <div className="p-4 text-center">
                <Button
                  variant="outline"
                  onClick={handleLoadMore}
                  disabled={loadingMore}
                  className="w-full"
                >
                  {loadingMore ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin mr-2" />
                      Loading...
                    </>
                  ) : (
                    'Load More History'
                  )}
                </Button>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

const getFieldDisplayName = (field?: string) => {
  if (!field) return ''
  const names: Record<string, string> = {
    status: 'Status',
    notes: 'Notes',
    cover_letter_text: 'Cover Letter',
    interview_date: 'Interview Date',
    company_name: 'Company Name',
    title: 'Title',
    is_completed: 'Completed',
    reminder_type: 'Reminder Type',
    due_date: 'Due Date',
  }
  return names[field] || field
}

interface HistoryEntryCardProps {
  entry: ApplicationHistory
  index: number
  sortOrder: 'desc' | 'asc'
}

function HistoryEntryCard({ entry, index, sortOrder }: HistoryEntryCardProps) {
  const actionInfo = getActionInfo(entry.action_type)
  const date = parseISO(entry.created_at)
  const isFirst = index === 0
  const isLast = index === (sortOrder === 'desc' ? 'last' : 0) // Simplified

  return (
    <div className="relative p-4 hover:bg-gray-50">
      {/* Timeline line */}
      <div className="absolute left-7 top-0 bottom-0 w-0.5 bg-gray-200" />
      <div className="absolute left-7 top-0 w-0.5 h-1/2 bg-gray-200" style={{ display: isFirst ? 'none' : 'block' }} />

      <div className="flex items-start gap-4 ml-14">
        {/* Timeline dot */}
        <div className="relative flex-shrink-0">
          <div className={`w-3 h-3 rounded-full border-2 border-white ${actionInfo.color.replace('text-', 'bg-').replace('bg-', 'bg-')}`} />
          <div className="absolute left-1/2 top-2 -translate-x-1/2 w-0.5 h-full bg-gray-200" style={{ display: isLast ? 'none' : 'block' }} />
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1">
              <actionInfo.icon className={`h-4 w-4 ${actionInfo.color}`} />
              <span className="font-medium text-gray-900">{actionInfo.label}</span>
            </div>
            <Badge variant="outline" className={actionInfo.color}>{entry.action_label}</Badge>
            <span className="text-xs text-gray-400 ml-auto">
              {format(date, 'MMM d, yyyy HH:mm')} • {formatDistanceToNow(date, { addSuffix: true })}
            </span>
          </div>

          {entry.description && (
            <p className="mt-1 text-sm text-gray-600">{entry.description}</p>
          )}

          {(entry.field_name || entry.old_value || entry.new_value) && (
            <div className="mt-2 space-y-1">
              {entry.field_name && (
                <div className="flex items-center gap-2 text-sm">
                  <span className="text-gray-500 font-medium w-24">Field:</span>
                  <span className="text-gray-900">{getFieldDisplayName(entry.field_name)}</span>
                </div>
              )}
              {entry.old_value && (
                <div className="flex items-start gap-2 text-sm">
                  <span className="text-gray-500 font-medium w-24">Old:</span>
                  <span className="text-red-600 font-mono text-xs bg-red-50 px-1.5 py-0.5 rounded break-all max-w-full">
                    {entry.old_value}
                  </span>
                </div>
              )}
              {entry.new_value && (
                <div className="flex items-start gap-2 text-sm">
                  <span className="text-gray-500 font-medium w-24">New:</span>
                  <span className="text-green-600 font-mono text-xs bg-green-50 px-1.5 py-0.5 rounded break-all max-w-full">
                    {entry.new_value}
                  </span>
                </div>
              )}
            </div>
          )}

          {Object.keys(entry.metadata || {}).length > 0 && (
            <details className="mt-2">
              <summary className="text-xs text-gray-500 cursor-pointer hover:text-gray-700">
                View metadata
              </summary>
              <pre className="mt-1 text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto">
                {JSON.stringify(entry.metadata, null, 2)}
              </pre>
            </details>
          )}
        </div>
      </div>
    </div>
  )
}