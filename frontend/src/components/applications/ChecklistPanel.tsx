import { useState, useEffect, useCallback } from 'react'
import { FileText, CheckCircle, Circle, Plus, Edit2, Trash2, Loader2, MoreVertical, AlertCircle, Calendar, Upload, ExternalLink, ArrowUp, ArrowDown } from 'lucide-react'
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
import type { ApplicationChecklist, ChecklistItemCreate, ChecklistItemUpdate, ChecklistCategory } from '../../types'

interface ChecklistPanelProps {
  applicationId: string
}

const CHECKLIST_CATEGORIES: { value: ChecklistCategory; label: string; icon: React.ElementType; color: string; description: string }[] = [
  { value: 'documents', label: 'Documents', icon: FileText, color: 'text-blue-500 bg-blue-100', description: 'CV, cover letter, transcripts, etc.' },
  { value: 'preparation', label: 'Preparation', icon: AlertCircle, color: 'text-purple-500 bg-purple-100', description: 'Research, interview prep, portfolio' },
  { value: 'submission', label: 'Submission', icon: Upload, color: 'text-green-500 bg-green-100', description: 'Application submission tasks' },
  { value: 'follow_up', label: 'Follow-up', icon: ArrowUp, color: 'text-orange-500 bg-orange-100', description: 'Post-submission follow-ups' },
  { value: 'interview', label: 'Interview', icon: Calendar, color: 'text-pink-500 bg-pink-100', description: 'Interview scheduling & prep' },
  { value: 'offer', label: 'Offer', icon: CheckCircle, color: 'text-emerald-500 bg-emerald-100', description: 'Offer negotiation & acceptance' },
  { value: 'custom', label: 'Custom', icon: FileText, color: 'text-gray-500 bg-gray-100', description: 'Custom checklist items' },
]

const getCategoryInfo = (category: ChecklistCategory) => {
  return CHECKLIST_CATEGORIES.find(c => c.value === category) || CHECKLIST_CATEGORIES[0]
}

const getDueDateStatus = (dueDate?: string) => {
  if (!dueDate) return null
  const due = parseISO(dueDate)
  if (isPast(due)) return 'overdue'
  if (isToday(due)) return 'today'
  return 'upcoming'
}

export function ChecklistPanel({ applicationId }: ChecklistPanelProps) {
  const [checklist, setChecklist] = useState<ApplicationChecklist[]>([])
  const [loading, setLoading] = useState(true)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingItem, setEditingItem] = useState<ApplicationChecklist | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [categoryFilter, setCategoryFilter] = useState<ChecklistCategory | 'all'>('all')
  const [formData, setFormData] = useState<ChecklistItemCreate>({
    title: '',
    description: '',
    category: 'documents',
    is_required: false,
    due_date: undefined,
    document_id: undefined,
    external_url: '',
    sort_order: 0,
  })

  const loadChecklist = useCallback(async () => {
    try {
      const category = categoryFilter !== 'all' ? categoryFilter : undefined
      const response = await enhancedApplicationsApi.listChecklist(applicationId, category)
      setChecklist(response.data)
    } catch (error) {
      console.error('Failed to load checklist:', error)
      toast.error('Failed to load checklist')
    } finally {
      setLoading(false)
    }
  }, [applicationId, categoryFilter])

  useEffect(() => {
    loadChecklist()
  }, [loadChecklist])

  const resetForm = () => {
    setFormData({
      title: '',
      description: '',
      category: 'documents',
      is_required: false,
      due_date: undefined,
      document_id: undefined,
      external_url: '',
      sort_order: checklist.length,
    })
    setEditingItem(null)
  }

  const openCreateDialog = () => {
    resetForm()
    setDialogOpen(true)
  }

  const openEditDialog = (item: ApplicationChecklist) => {
    setFormData({
      title: item.title,
      description: item.description || '',
      category: item.category,
      is_required: item.is_required,
      due_date: item.due_date,
      document_id: item.document_id,
      external_url: item.external_url || '',
      sort_order: item.sort_order,
    })
    setEditingItem(item)
    setDialogOpen(true)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const submitData = { ...formData }
      if (editingItem) {
        const updateData: ChecklistItemUpdate = { ...submitData }
        const response = await enhancedApplicationsApi.updateChecklistItem(applicationId, editingItem.id, updateData)
        setChecklist(prev => prev.map(i => i.id === editingItem.id ? response.data : i))
        toast.success('Checklist item updated')
      } else {
        const response = await enhancedApplicationsApi.createChecklistItem(applicationId, submitData)
        setChecklist(prev => [...prev, response.data])
        toast.success('Checklist item added')
      }
      setDialogOpen(false)
      resetForm()
    } catch (error) {
      console.error('Failed to save checklist item:', error)
      toast.error('Failed to save checklist item')
    } finally {
      setSubmitting(false)
    }
  }

  const handleToggle = async (item: ApplicationChecklist) => {
    try {
      const response = await enhancedApplicationsApi.updateChecklistItem(applicationId, item.id, {
        is_completed: !item.is_completed,
      })
      setChecklist(prev => prev.map(i => i.id === item.id ? response.data : i))
      toast.success(item.is_completed ? 'Item unchecked' : 'Item completed')
    } catch (error) {
      console.error('Failed to toggle checklist item:', error)
      toast.error('Failed to update checklist item')
    }
  }

  const handleDelete = async (itemId: string) => {
    if (!confirm('Delete this checklist item?')) return
    try {
      await enhancedApplicationsApi.deleteChecklistItem(applicationId, itemId)
      setChecklist(prev => prev.filter(i => i.id !== itemId))
      toast.success('Checklist item deleted')
    } catch (error) {
      console.error('Failed to delete checklist item:', error)
      toast.error('Failed to delete checklist item')
    }
  }

  const handleReorder = async (itemId: string, direction: 'up' | 'down') => {
    const index = checklist.findIndex(i => i.id === itemId)
    if (index === -1) return

    const newIndex = direction === 'up' ? index - 1 : index + 1
    if (newIndex < 0 || newIndex >= checklist.length) return

    const newOrder = [...checklist]
    const [moved] = newOrder.splice(index, 1)
    newOrder.splice(newIndex, 0, moved)

    const itemIds = newOrder.map(i => i.id)
    try {
      const response = await enhancedApplicationsApi.reorderChecklist(applicationId, itemIds)
      setChecklist(response.data)
    } catch (error) {
      console.error('Failed to reorder checklist:', error)
      toast.error('Failed to reorder checklist')
    }
  }

  // Group by category
  const grouped = checklist.reduce((acc, item) => {
    if (!acc[item.category]) acc[item.category] = []
    acc[item.category].push(item)
    return acc
  }, {} as Record<ChecklistCategory, ApplicationChecklist[]>)

  // Sort items within each category by sort_order
  Object.values(grouped).forEach(items => {
    items.sort((a, b) => a.sort_order - b.sort_order)
  })

  const completedCount = checklist.filter(i => i.is_completed).length
  const totalCount = checklist.length
  const requiredCount = checklist.filter(i => i.is_required).length
  const requiredCompleted = checklist.filter(i => i.is_required && i.is_completed).length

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
              <FileText className="h-5 w-5 text-primary-500" />
              Document Checklist
            </CardTitle>
            <CardDescription className="flex items-center gap-4">
              <span className="flex items-center gap-1">
                <Badge variant="outline" className="gap-1">
                  <CheckCircle className="h-3 w-3" />
                  {completedCount}/{totalCount}
                </Badge>
              </span>
              {requiredCount > 0 && (
                <span className="flex items-center gap-1">
                  <Badge variant="outline" className={`gap-1 ${requiredCompleted === requiredCount ? 'text-green-600 border-green-300' : 'text-orange-600 border-orange-300'}`}>
                    <AlertCircle className="h-3 w-3" />
                    {requiredCompleted}/{requiredCount} required
                  </Badge>
                </span>
              )}
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Select value={categoryFilter} onValueChange={v => setCategoryFilter(v as ChecklistCategory | 'all')}>
              <SelectTrigger className="w-[160px]">
                <SelectValue placeholder="All categories" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Categories</SelectItem>
                {CHECKLIST_CATEGORIES.map(c => (
                  <SelectItem key={c.value} value={c.value}>
                    <div className="flex items-center gap-2">
                      <c.icon className={`h-4 w-4 ${c.color}`} />
                      {c.label}
                    </div>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button onClick={openCreateDialog} size="sm">
              <Plus className="h-4 w-4 mr-1" />
              Add Item
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-y-auto p-0">
        {checklist.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <FileText className="h-12 w-12 mx-auto mb-4 text-gray-300" />
            <p className="mb-4">No checklist items yet</p>
            <Button onClick={openCreateDialog}>
              <Plus className="h-4 w-4 mr-1" />
              Create First Item
            </Button>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {CHECKLIST_CATEGORIES.map(category => {
              const items = grouped[category.value] || []
              if (items.length === 0) return null

              const catCompleted = items.filter(i => i.is_completed).length
              const catTotal = items.length

              return (
                <div key={category.value} className="border-b border-gray-100 last:border-0">
                  <div className="px-4 py-3 bg-gray-50 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <category.icon className={`h-5 w-5 ${category.color}`} />
                      <div>
                        <h4 className="font-medium text-gray-900">{category.label}</h4>
                        <p className="text-xs text-gray-500">{category.description}</p>
                      </div>
                    </div>
                    <Badge variant="outline" className="gap-1">
                      <CheckCircle className="h-3 w-3" />
                      {catCompleted}/{catTotal}
                    </Badge>
                  </div>
                  <div className="divide-y divide-gray-100">
                    {items.map((item, index) => (
                      <ChecklistItemCard
                        key={item.id}
                        item={item}
                        index={index}
                        total={items.length}
                        onToggle={handleToggle}
                        onEdit={openEditDialog}
                        onDelete={handleDelete}
                        onMoveUp={() => handleReorder(item.id, 'up')}
                        onMoveDown={() => handleReorder(item.id, 'down')}
                      />
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
        )}

        {/* Create/Edit Dialog */}
        <Dialog open={dialogOpen}>
          <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto" onOpenChange={setDialogOpen}>
            <DialogHeader>
              <DialogTitle>{editingItem ? 'Edit Checklist Item' : 'Add Checklist Item'}</DialogTitle>
              <DialogDescription>
                {editingItem ? 'Update checklist item details' : 'Add a new item to your application checklist'}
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
                    placeholder="e.g., Tailored CV for this role"
                  />
                </div>

                <div>
                  <Label htmlFor="category">Category</Label>
                  <Select
                    value={formData.category}
                    onValueChange={v => setFormData({ ...formData, category: v as ChecklistCategory })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select category" />
                    </SelectTrigger>
                    <SelectContent>
                      {CHECKLIST_CATEGORIES.map(({ value, label, icon: Icon, color }) => (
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

                <div>
                  <Label htmlFor="description">Description</Label>
                  <Textarea
                    id="description"
                    value={formData.description}
                    onChange={e => setFormData({ ...formData, description: e.target.value })}
                    rows={2}
                    placeholder="Details or notes..."
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      id="is_required"
                      checked={formData.is_required}
                      onChange={e => setFormData({ ...formData, is_required: e.target.checked })}
                      className="rounded border-gray-300 text-primary-500 focus:ring-primary-500"
                    />
                    <Label htmlFor="is_required" className="cursor-pointer mb-0">Required</Label>
                  </div>
                  <div>
                    <Label htmlFor="due_date">Due Date (optional)</Label>
                    <Input
                      id="due_date"
                      type="date"
                      value={formData.due_date?.split('T')[0] || ''}
                      onChange={e => setFormData({ ...formData, due_date: e.target.value ? new Date(e.target.value).toISOString() : undefined })}
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="external_url">External Link (optional)</Label>
                  <Input
                    id="external_url"
                    type="url"
                    value={formData.external_url}
                    onChange={e => setFormData({ ...formData, external_url: e.target.value })}
                    placeholder="https://example.com/document"
                  />
                </div>

                <div>
                  <Label htmlFor="sort_order">Sort Order</Label>
                  <Input
                    id="sort_order"
                    type="number"
                    min="0"
                    value={formData.sort_order}
                    onChange={e => setFormData({ ...formData, sort_order: parseInt(e.target.value) || 0 })}
                  />
                </div>
              </div>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={submitting}>
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <span>{editingItem ? 'Save Changes' : 'Add Item'}</span>}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </CardContent>
    </Card>
  )
}

interface ChecklistItemCardProps {
  item: ApplicationChecklist
  index: number
  total: number
  onToggle: (item: ApplicationChecklist) => void
  onEdit: (item: ApplicationChecklist) => void
  onDelete: (itemId: string) => void
  onMoveUp: () => void
  onMoveDown: () => void
}

function ChecklistItemCard({ item, index, total, onToggle, onEdit, onDelete, onMoveUp, onMoveDown }: ChecklistItemCardProps) {
  const categoryInfo = getCategoryInfo(item.category)
  const dueDateStatus = item.due_date ? getDueDateStatus(item.due_date) : null
  const dueDate = item.due_date ? parseISO(item.due_date) : null

  return (
    <div className={`p-4 hover:bg-gray-50 ${item.is_completed ? 'opacity-60 bg-green-50' : ''}`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className={`h-6 w-6 p-0 ${item.is_completed ? 'text-green-600' : 'text-gray-400'}`}
              onClick={() => onToggle(item)}
              aria-label={item.is_completed ? 'Uncheck' : 'Complete'}
            >
              {item.is_completed ? (
                <CheckCircle className="h-5 w-5" />
              ) : (
                <Circle className="h-5 w-5" />
              )}
            </Button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h4 className={`font-medium truncate ${item.is_completed ? 'line-through text-gray-500' : 'text-gray-900'}`}>
                  {item.title}
                </h4>
                {item.is_required && (
                  <Badge variant="destructive" className="text-xs">Required</Badge>
                )}
                <Badge variant="outline" className={`text-xs gap-1 ${categoryInfo.color}`}>
                  <categoryInfo.icon className="h-3 w-3" />
                  {categoryInfo.label}
                </Badge>
              </div>
              {item.description && (
                <p className={`text-sm mt-1 ${item.is_completed ? 'text-gray-400 line-through' : 'text-gray-600'}`}>
                  {item.description}
                </p>
              )}
              <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
                {dueDate && (
                  <span className={`flex items-center gap-1 ${dueDateStatus === 'overdue' ? 'text-red-600 font-medium' : dueDateStatus === 'today' ? 'text-orange-600 font-medium' : 'text-gray-500'}`}>
                    <Calendar className="h-3 w-3" />
                    Due: {format(dueDate, 'MMM d, yyyy')}
                    {dueDateStatus && (
                      <span className="ml-1 px-1.5 py-0.5 text-[10px] rounded-full bg-current/10">
                        {dueDateStatus === 'overdue' ? `Overdue by ${formatDistanceToNow(dueDate)}` :
                         dueDateStatus === 'today' ? 'Due today' :
                         `In ${formatDistanceToNow(dueDate)}`}
                      </span>
                    )}
                  </span>
                )}
                {item.external_url && (
                  <a href={item.external_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-primary-600 hover:underline">
                    <ExternalLink className="h-3 w-3" />
                    Link
                  </a>
                )}
                {item.document_id && (
                  <Badge variant="secondary" className="flex items-center gap-1">
                    <FileText className="h-3 w-3" />
                    Document attached
                  </Badge>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" className="h-7 w-7 p-0" onClick={onMoveUp} disabled={index === 0} aria-label="Move up">
            <ArrowUp className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7 p-0" onClick={onMoveDown} disabled={index === total - 1} aria-label="Move down">
            <ArrowDown className="h-4 w-4" />
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" className="h-7 w-7 p-0">
                <MoreVertical className="h-4 w-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => onEdit(item)}>
                <Edit2 className="h-4 w-4 mr-2" /> Edit
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={() => onToggle(item)}>
                {item.is_completed ? (
                  <> <Circle className="h-4 w-4 mr-2" /> Mark Incomplete</>
                ) : (
                  <> <CheckCircle className="h-4 w-4 mr-2" /> Mark Complete</>
                )}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={() => onDelete(item.id)} className="text-red-600">
                <Trash2 className="h-4 w-4 mr-2" /> Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </div>
  )
}