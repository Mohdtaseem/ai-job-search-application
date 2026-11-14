import { useState, useEffect, useCallback } from 'react'
import { Bell, Clock, CheckCircle, AlertCircle, Calendar, Plus, Edit2, Trash2, Loader2, MoreVertical, RotateCcw, Flag, MessageSquare, Heart, Star } from 'lucide-react'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Textarea } from '../ui/Textarea'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { Label } from '../ui/Label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/Select'
import { Badge } from '../ui/Badge'
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '../ui/Dialog'
import { format, formatDistanceToNow, isPast, isToday, parseISO } from 'date-fns'
import { toast } from 'react-hot-toast'
import { enhancedApplicationsApi } from '../../lib/api'
import type { ApplicationReminder, ReminderCreate, ReminderUpdate, ReminderType, ReminderStatus } from '../../types'

interface RemindersPanelProps {
  applicationId: string
}

const REMINDER_TYPES: { value: ReminderType; label: string; icon: React.ElementType; color: string }[] = [
  { value: 'follow_up', label: 'Follow-up', icon: MessageSquare, color: 'text-blue-500 bg-blue-100' },
  { value: 'interview_prep', label: 'Interview Prep', icon: Star, color: 'text-purple-500 bg-purple-100' },
  { value: 'thank_you', label: 'Thank You Note', icon: Heart, color: 'text-pink-500 bg-pink-100' },
  { value: 'check_status', label: 'Check Status', icon: AlertCircle, color: 'text-orange-500 bg-orange-100' },
  { value: 'deadline', label: 'Deadline', icon: Flag, color: 'text-red-500 bg-red-100' },
  { value: 'custom', label: 'Custom', icon: Bell, color: 'text-gray-500 bg-gray-100' },
]

const REMINDER_STATUSES: { value: ReminderStatus; label: string; color: string }[] = [
  { value: 'pending', label: 'Pending', color: 'text-blue-600 bg-blue-100' },
  { value: 'completed', label: 'Completed', color: 'text-green-600 bg-green-100' },
  { value: 'snoozed', label: 'Snoozed', color: 'text-yellow-600 bg-yellow-100' },
  { value: 'dismissed', label: 'Dismissed', color: 'text-gray-600 bg-gray-100' },
]

const getTypeInfo = (type: ReminderType) => {
  return REMINDER_TYPES.find(t => t.value === type) || REMINDER_TYPES[REMINDER_TYPES.length - 1]
}

const getStatusInfo = (status: ReminderStatus) => {
  return REMINDER_STATUSES.find(s => s.value === status) || REMINDER_STATUSES[0]
}

const getDueDateStatus = (dueDate: string, status: ReminderStatus) => {
  if (status === 'completed' || status === 'dismissed') return null
  const due = parseISO(dueDate)
  if (isPast(due)) return 'overdue'
  if (isToday(due)) return 'today'
  return 'upcoming'
}

export function RemindersPanel({ applicationId }: RemindersPanelProps) {
  const [reminders, setReminders] = useState<ApplicationReminder[]>([])
  const [loading, setLoading] = useState(true)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingReminder, setEditingReminder] = useState<ApplicationReminder | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [statusFilter, setStatusFilter] = useState<ReminderStatus | 'all'>('all')
  const [formData, setFormData] = useState<ReminderCreate>({
    title: '',
    description: '',
    reminder_type: 'follow_up',
    due_date: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString(),
    reminder_date: undefined,
    contact_id: undefined,
    is_recurring: false,
    recurrence_rule: undefined,
    priority: 0,
  })

  const loadReminders = useCallback(async () => {
    try {
      const status = statusFilter !== 'all' ? statusFilter : undefined
      const response = await enhancedApplicationsApi.listReminders(applicationId, status)
      setReminders(response.data)
    } catch (error) {
      console.error('Failed to load reminders:', error)
      toast.error('Failed to load reminders')
    } finally {
      setLoading(false)
    }
  }, [applicationId, statusFilter])

  useEffect(() => {
    loadReminders()
  }, [loadReminders])

  const resetForm = () => {
    setFormData({
      title: '',
      description: '',
      reminder_type: 'follow_up',
      due_date: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString(),
      reminder_date: undefined,
      contact_id: undefined,
      is_recurring: false,
      recurrence_rule: undefined,
      priority: 0,
    })
    setEditingReminder(null)
  }

  const openCreateDialog = () => {
    resetForm()
    setDialogOpen(true)
  }

  const openEditDialog = (reminder: ApplicationReminder) => {
    setFormData({
      title: reminder.title,
      description: reminder.description || '',
      reminder_type: reminder.reminder_type,
      due_date: reminder.due_date,
      reminder_date: reminder.reminder_date || undefined,
      contact_id: reminder.contact_id,
      is_recurring: reminder.is_recurring,
      recurrence_rule: reminder.recurrence_rule || undefined,
      priority: reminder.priority,
    })
    setEditingReminder(reminder)
    setDialogOpen(true)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      if (editingReminder) {
        const updateData: ReminderUpdate = { ...formData }
        const response = await enhancedApplicationsApi.updateReminder(applicationId, editingReminder.id, updateData)
        setReminders(prev => prev.map(r => r.id === editingReminder.id ? response.data : r))
        toast.success('Reminder updated')
      } else {
        const response = await enhancedApplicationsApi.createReminder(applicationId, formData)
        setReminders(prev => [response.data, ...prev])
        toast.success('Reminder created')
      }
      setDialogOpen(false)
      resetForm()
    } catch (error) {
      console.error('Failed to save reminder:', error)
      toast.error('Failed to save reminder')
    } finally {
      setSubmitting(false)
    }
  }

  const handleComplete = async (reminder: ApplicationReminder) => {
    try {
      const response = await enhancedApplicationsApi.updateReminder(applicationId, reminder.id, { status: 'completed' })
      setReminders(prev => prev.map(r => r.id === reminder.id ? response.data : r))
      toast.success('Reminder completed')
    } catch (error) {
      console.error('Failed to complete reminder:', error)
      toast.error('Failed to complete reminder')
    }
  }

  const handleSnooze = async (reminder: ApplicationReminder) => {
    const days = prompt('Snooze for how many days?', '3')
    if (!days) return
    const snoozeUntil = new Date()
    snoozeUntil.setDate(snoozeUntil.getDate() + parseInt(days))
    try {
      const response = await enhancedApplicationsApi.snoozeReminder(applicationId, reminder.id, snoozeUntil.toISOString())
      setReminders(prev => prev.map(r => r.id === reminder.id ? response.data : r))
      toast.success(`Reminder snoozed for ${days} day(s)`)
    } catch (error) {
      console.error('Failed to snooze reminder:', error)
      toast.error('Failed to snooze reminder')
    }
  }

  const handleDelete = async (reminderId: string) => {
    if (!confirm('Delete this reminder?')) return
    try {
      await enhancedApplicationsApi.deleteReminder(applicationId, reminderId)
      setReminders(prev => prev.filter(r => r.id !== reminderId))
      toast.success('Reminder deleted')
    } catch (error) {
      console.error('Failed to delete reminder:', error)
      toast.error('Failed to delete reminder')
    }
  }

  const sortedReminders = [...reminders].sort((a, b) => {
    // Sort by status (pending first), then by due date
    const statusOrder: Record<ReminderStatus, number> = { pending: 0, snoozed: 1, completed: 2, dismissed: 3 }
    if (statusOrder[a.status] !== statusOrder[b.status]) {
      return statusOrder[a.status] - statusOrder[b.status]
    }
    return new Date(a.due_date).getTime() - new Date(b.due_date).getTime()
  })

  const pendingCount = reminders.filter(r => r.status === 'pending').length
  const overdueCount = reminders.filter(r => {
    if (r.status !== 'pending') return false
    return isPast(parseISO(r.due_date))
  }).length

  if (loading) {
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
              <Bell className="h-5 w-5 text-primary-500" />
              Follow-up Reminders
            </CardTitle>
            <CardDescription className="flex items-center gap-4">
              <span className="flex items-center gap-1">
                <Badge variant="outline" className="gap-1">
                  <Clock className="h-3 w-3" />
                  {pendingCount} pending
                </Badge>
              </span>
              {overdueCount > 0 && (
                <span className="flex items-center gap-1">
                  <Badge variant="destructive" className="gap-1">
                    <AlertCircle className="h-3 w-3" />
                    {overdueCount} overdue
                  </Badge>
                </span>
              )}
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Select value={statusFilter} onValueChange={v => setStatusFilter(v as ReminderStatus | 'all')}>
              <SelectTrigger className="w-[160px]">
                <SelectValue placeholder="All statuses" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Statuses</SelectItem>
                {REMINDER_STATUSES.map(s => (
                  <SelectItem key={s.value} value={s.value}>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className={s.color}>{s.label}</Badge>
                    </div>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button onClick={openCreateDialog} size="sm">
              <Plus className="h-4 w-4 mr-1" />
              Add Reminder
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-y-auto p-0">
        {reminders.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <Bell className="h-12 w-12 mx-auto mb-4 text-gray-300" />
            <p className="mb-4">No reminders set</p>
            <Button onClick={openCreateDialog}>
              <Plus className="h-4 w-4 mr-1" />
              Create First Reminder
            </Button>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {sortedReminders.map(reminder => (
              <ReminderCard
                key={reminder.id}
                reminder={reminder}
                onEdit={openEditDialog}
                onComplete={handleComplete}
                onSnooze={handleSnooze}
                onDelete={handleDelete}
              />
            ))}
          </div>
        )}

        {/* Create/Edit Dialog */}
        <Dialog open={dialogOpen}>
          <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto" onOpenChange={setDialogOpen}>
            <DialogHeader>
              <DialogTitle>{editingReminder ? 'Edit Reminder' : 'Create Reminder'}</DialogTitle>
              <DialogDescription>
                {editingReminder ? 'Update reminder details' : 'Set a new follow-up reminder for this application'}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleSubmit}>
              <div className="grid gap-4 py-4">
                <div>
                  <Label htmlFor="title">Title *</Label>
                  <Input
                    id="title"
                    value={formData.title}
                    onChange={e => setFormData({ ...formData, title: e.target.value })}
                    required
                    placeholder="e.g., Follow up with hiring manager"
                  />
                </div>

                <div>
                  <Label htmlFor="reminder_type">Type</Label>
                  <Select
                    value={formData.reminder_type}
                    onValueChange={v => setFormData({ ...formData, reminder_type: v as ReminderType })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select type" />
                    </SelectTrigger>
                    <SelectContent>
                      {REMINDER_TYPES.map(({ value, label, icon: Icon, color }) => (
                        <SelectItem key={value} value={value}>
                          <div className="flex items-center gap-2">
                            <Icon className={`h-4 w-4 ${color}`} />
                            {label}
                          </div>
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label htmlFor="due_date">Due Date *</Label>
                    <Input
                      id="due_date"
                      type="datetime-local"
                      value={formData.due_date.slice(0, 16)}
                      onChange={e => setFormData({ ...formData, due_date: new Date(e.target.value).toISOString() })}
                      required
                    />
                  </div>
                  <div>
                    <Label htmlFor="reminder_date">Reminder Notification (optional)</Label>
                    <Input
                      id="reminder_date"
                      type="datetime-local"
                      value={formData.reminder_date?.slice(0, 16) || ''}
                      onChange={e => setFormData({ ...formData, reminder_date: e.target.value ? new Date(e.target.value).toISOString() : undefined })}
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="priority">Priority</Label>
                  <Select
                    value={(formData.priority ?? 0).toString()}
                    onValueChange={v => setFormData({ ...formData, priority: parseInt(v) })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Normal" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="0">Normal</SelectItem>
                      <SelectItem value="1">High</SelectItem>
                      <SelectItem value="2">Urgent</SelectItem>
                      <SelectItem value="-1">Low</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="is_recurring"
                    checked={formData.is_recurring}
                    onChange={e => setFormData({ ...formData, is_recurring: e.target.checked })}
                    className="rounded border-gray-300 text-primary-500 focus:ring-primary-500"
                  />
                  <Label htmlFor="is_recurring" className="cursor-pointer mb-0">Recurring</Label>
                </div>

                {formData.is_recurring && (
                  <div>
                    <Label htmlFor="recurrence_rule">Recurrence Rule (RRULE)</Label>
                    <Input
                      id="recurrence_rule"
                      value={formData.recurrence_rule || ''}
                      onChange={e => setFormData({ ...formData, recurrence_rule: e.target.value || undefined })}
                      placeholder="FREQ=WEEKLY;INTERVAL=1"
                      className="font-mono text-sm"
                    />
                    <p className="text-xs text-gray-500 mt-1">See RFC 5545 for RRULE format</p>
                  </div>
                )}

                <div>
                  <Label htmlFor="description">Description</Label>
                  <Textarea
                    id="description"
                    value={formData.description}
                    onChange={e => setFormData({ ...formData, description: e.target.value })}
                    rows={3}
                    placeholder="Additional details..."
                  />
                </div>
              </div>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={submitting}>
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <span>{editingReminder ? 'Save Changes' : 'Create Reminder'}</span>}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </CardContent>
    </Card>
  )
}

interface ReminderCardProps {
  reminder: ApplicationReminder
  onEdit: (reminder: ApplicationReminder) => void
  onComplete: (reminder: ApplicationReminder) => void
  onSnooze: (reminder: ApplicationReminder) => void
  onDelete: (reminderId: string) => void
}

function ReminderCard({ reminder, onEdit, onComplete, onSnooze, onDelete }: ReminderCardProps) {
  const typeInfo = getTypeInfo(reminder.reminder_type)
  const statusInfo = getStatusInfo(reminder.status)
  const dueDateStatus = getDueDateStatus(reminder.due_date, reminder.status)
  const dueDate = parseISO(reminder.due_date)

  return (
    <div className={`p-4 hover:bg-gray-50 ${reminder.status === 'completed' ? 'opacity-60' : ''}`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3">
            <div className={`flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center ${typeInfo.color}`}>
              <typeInfo.icon className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h4 className="font-semibold text-gray-900 truncate">{reminder.title}</h4>
                <Badge variant="outline" className={statusInfo.color}>{statusInfo.label}</Badge>
                {reminder.priority > 0 && (
                  <Badge variant="destructive">Priority {reminder.priority}</Badge>
                )}
                {reminder.priority < 0 && (
                  <Badge variant="secondary">Low Priority</Badge>
                )}
              </div>
              <p className="text-sm text-gray-500 capitalize">{typeInfo.label}</p>
            </div>
          </div>

          {reminder.description && (
            <p className="mt-2 text-sm text-gray-600">{reminder.description}</p>
          )}

          <div className="mt-3 flex flex-wrap items-center gap-4 text-sm">
            <span className={`flex items-center gap-1 ${dueDateStatus === 'overdue' ? 'text-red-600 font-medium' : dueDateStatus === 'today' ? 'text-orange-600 font-medium' : 'text-gray-500'}`}>
              <Calendar className="h-3.5 w-3.5" />
              Due: {format(dueDate, 'MMM d, yyyy HH:mm')}
              {dueDateStatus && (
                <span className="ml-1 px-1.5 py-0.5 text-xs rounded-full bg-current/10">
                  {dueDateStatus === 'overdue' ? `Overdue by ${formatDistanceToNow(dueDate)}` :
                   dueDateStatus === 'today' ? 'Due today' :
                   `In ${formatDistanceToNow(dueDate)}`}
                </span>
              )}
            </span>

            {reminder.reminder_date && (
              <span className="flex items-center gap-1 text-gray-500">
                <Clock className="h-3.5 w-3.5" />
                Notify: {format(parseISO(reminder.reminder_date), 'MMM d, HH:mm')}
              </span>
            )}

            {reminder.is_recurring && (
              <Badge variant="outline" className="flex items-center gap-1">
                <RotateCcw className="h-3 w-3" />
                Recurring
              </Badge>
            )}

            {reminder.snoozed_until && (
              <Badge variant="secondary" className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                Snoozed until {format(parseISO(reminder.snoozed_until), 'MMM d')}
              </Badge>
            )}

            {reminder.completed_at && (
              <span className="flex items-center gap-1 text-green-600 text-sm">
                <CheckCircle className="h-3.5 w-3.5" />
                Completed {formatDistanceToNow(parseISO(reminder.completed_at))} ago
              </span>
            )}
          </div>
        </div>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" className="h-8 w-8">
              <MoreVertical className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => onEdit(reminder)}>
              <Edit2 className="h-4 w-4 mr-2" /> Edit
            </DropdownMenuItem>
            {reminder.status === 'pending' && (
              <>
                <DropdownMenuItem onClick={() => onComplete(reminder)}>
                  <CheckCircle className="h-4 w-4 mr-2" /> Mark Complete
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => onSnooze(reminder)}>
                  <Clock className="h-4 w-4 mr-2" /> Snooze
                </DropdownMenuItem>
              </>
            )}
            {reminder.status === 'snoozed' && (
              <DropdownMenuItem onClick={() => onComplete(reminder)}>
                <CheckCircle className="h-4 w-4 mr-2" /> Mark Complete
              </DropdownMenuItem>
            )}
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => onDelete(reminder.id)} className="text-red-600">
              <Trash2 className="h-4 w-4 mr-2" /> Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  )
}