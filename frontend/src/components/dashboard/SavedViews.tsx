import { useState } from 'react'
import { Save, Eye, Trash2, LayoutDashboard, MoreVertical } from 'lucide-react'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '../ui/Card'
import type { KanbanFilters } from '../../types'

interface SavedView {
  id: string
  name: string
  filters: KanbanFilters
  isDefault: boolean
}

const DEFAULT_FILTERS: KanbanFilters = {
  search: '',
  dateFrom: '',
  dateTo: '',
  minScore: '',
  company: '',
  statuses: [],
}

const STORAGE_KEY = 'kanban-saved-views'

export function SavedViews({
  currentFilters,
  onFiltersChange,
}: {
  currentFilters: KanbanFilters
  onFiltersChange: (filters: KanbanFilters) => void
}) {
  const [savedViews, setSavedViews] = useState<SavedView[]>(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY)
      return stored ? JSON.parse(stored) : []
    } catch {
      return []
    }
  })
  const [showSaveModal, setShowSaveModal] = useState(false)
  const [newViewName, setNewViewName] = useState('')

  const saveView = () => {
    if (!newViewName.trim()) return
    const newView: SavedView = {
      id: `view-${Date.now()}`,
      name: newViewName.trim(),
      filters: { ...currentFilters },
      isDefault: false,
    }
    setSavedViews((prev) => [...prev, newView])
    setShowSaveModal(false)
    setNewViewName('')
  }

  const loadView = (view: SavedView) => {
    onFiltersChange(view.filters)
  }

  const deleteView = (viewId: string) => {
    setSavedViews((prev) => prev.filter((v) => v.id !== viewId))
  }

  const setDefaultView = (viewId: string) => {
    setSavedViews((prev) =>
      prev.map((v) => ({ ...v, isDefault: v.id === viewId }))
    )
  }

  // Check if current filters match any saved view
  const activeView = savedViews.find(
    (v) => JSON.stringify(v.filters) === JSON.stringify(currentFilters)
  )

  // Quick filter presets
  const quickFilters = [
    { name: 'All Active', filters: { ...DEFAULT_FILTERS, statuses: ['draft', 'ready_to_send', 'submitted', 'interview'] } },
    { name: 'Submitted Only', filters: { ...DEFAULT_FILTERS, statuses: ['submitted'] } },
    { name: 'Interviews', filters: { ...DEFAULT_FILTERS, statuses: ['interview'] } },
    { name: 'Offers', filters: { ...DEFAULT_FILTERS, statuses: ['offer'] } },
    { name: 'High Score (80%+)', filters: { ...DEFAULT_FILTERS, minScore: '80' } },
    { name: 'This Month', filters: { ...DEFAULT_FILTERS, dateFrom: new Date(new Date().getFullYear(), new Date().getMonth(), 1).toISOString().split('T')[0] } },
  ]

  return (
    <div className="space-y-4">
      {/* Quick Filter Presets */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Quick Filters</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {quickFilters.map((qf) => (
              <Button
                key={qf.name}
                variant="outline"
                size="sm"
                className={activeView?.name === qf.name ? 'bg-primary-50 border-primary-300 text-primary-700' : ''}
                onClick={() => onFiltersChange(qf.filters)}
              >
                {qf.name}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Saved Views */}
      {savedViews.length > 0 && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Saved Views</CardTitle>
              <Button variant="ghost" size="sm" onClick={() => { setNewViewName(''); setShowSaveModal(true) }}>
                <Save className="h-4 w-4 mr-1" /> Save Current
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {savedViews.map((view) => (
                <div key={view.id} className="flex items-center justify-between p-2 bg-gray-50 rounded-lg">
                  <div className="flex items-center gap-2">
                    {view.isDefault && <LayoutDashboard className="h-4 w-4 text-primary-500" />}
                    <Button
                      variant="ghost"
                      size="sm"
                      className={activeView?.id === view.id ? 'bg-primary-50 text-primary-700' : 'text-gray-700'}
                      onClick={() => loadView(view)}
                    >
                      {view.name}
                    </Button>
                  </div>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="ghost" size="sm" className="p-1">
                        <MoreVertical className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem onClick={() => loadView(view)}>
                        <Eye className="h-4 w-4 mr-2" /> Load
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => setDefaultView(view.id)}>
                        <Save className="h-4 w-4 mr-2" /> Set as Default
                      </DropdownMenuItem>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem onClick={() => deleteView(view.id)} className="text-red-600">
                        <Trash2 className="h-4 w-4 mr-2" /> Delete
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Save View Modal */}
      {showSaveModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Save Current View</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input
                label="View Name"
                placeholder="e.g., My Active Applications"
                value={newViewName}
                onChange={(e) => setNewViewName(e.target.value)}
                autoFocus
              />
              <p className="text-sm text-gray-500">
                Saves current filters: {Object.entries(currentFilters).filter(([, v]) => v).map(([k]) => k).join(', ') || 'none'}
              </p>
            </CardContent>
            <CardFooter className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowSaveModal(false)}>Cancel</Button>
              <Button onClick={saveView} disabled={!newViewName.trim()}>Save View</Button>
            </CardFooter>
          </Card>
        </div>
      )}
    </div>
  )
}