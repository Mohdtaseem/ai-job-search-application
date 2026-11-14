import { useRef, useState, useCallback, useEffect } from 'react'
import { ChevronDown, ChevronRight, ChevronLeft } from 'lucide-react'
import { Card, CardHeader, CardTitle } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { JobCard } from './JobCard'
import { clsx } from 'clsx'
import type { Application, SavedJob } from '../../types'

interface KanbanColumnProps {
  status: Application['status']
  title: string
  applications: Application[]
  savedJobMap: Map<string, SavedJob>
  onDragStart: (e: React.DragEvent, appId: string) => void
  onDragEnd: (e: React.DragEvent) => void
  onDragOver: (e: React.DragEvent, status: Application['status']) => void
  onDrop: (e: React.DragEvent, status: Application['status']) => void
  onDragLeave: (e: React.DragEvent) => void
  onGenerateDocs: (appId: string) => void
  onSubmit: (appId: string) => void
  onViewDetails: (appId: string) => void
  onStatusChange: (appId: string, newStatus: Application['status']) => void
  isDraggingOver?: boolean
  isExpanded?: boolean
  onToggle?: () => void
}

const statusConfig: Record<Application['status'], {
  icon: string;
  badgeVariant: 'slate' | 'blue' | 'green' | 'purple' | 'yellow' | 'red';
  description: string
}> = {
  draft: {
    icon: '📝',
    badgeVariant: 'slate',
    description: 'Not started yet'
  },
  ready_to_send: {
    icon: '✅',
    badgeVariant: 'blue',
    description: 'Documents ready, ready to apply'
  },
  submitted: {
    icon: '📤',
    badgeVariant: 'green',
    description: 'Application submitted'
  },
  interview: {
    icon: '🎤',
    badgeVariant: 'purple',
    description: 'Interview scheduled/in progress'
  },
  offer: {
    icon: '🎉',
    badgeVariant: 'yellow',
    description: 'Job offer received'
  },
  rejected: {
    icon: '❌',
    badgeVariant: 'red',
    description: 'Application rejected'
  },
  withdrawn: {
    icon: '↩️',
    badgeVariant: 'slate',
    description: 'Application withdrawn'
  },
}

export function KanbanColumn({
  status,
  title,
  applications,
  savedJobMap,
  onDragStart,
  onDragEnd,
  onDragOver,
  onDrop,
  onDragLeave,
  onGenerateDocs,
  onSubmit,
  onViewDetails,
  onStatusChange,
  isDraggingOver = false,
  isExpanded = true,
  onToggle,
}: KanbanColumnProps) {
  const columnRef = useRef<HTMLDivElement>(null)
  const contentRef = useRef<HTMLDivElement>(null)
  const [dragOver, setDragOver] = useState(false)
  const [currentIndex, setCurrentIndex] = useState(0)
  const config = statusConfig[status]

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    if (!dragOver) setDragOver(true)
    onDragOver(e, status)
  }

  const handleDragLeave = (e: React.DragEvent) => {
    const rect = columnRef.current?.getBoundingClientRect()
    if (rect && (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom)) {
      setDragOver(false)
      onDragLeave(e)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    onDrop(e, status)
  }

  const isActive = dragOver || isDraggingOver

  // Clamp current index when applications array changes
  useEffect(() => {
    if (applications.length === 0) {
      setCurrentIndex(0)
    } else if (currentIndex >= applications.length) {
      setCurrentIndex(applications.length - 1)
    }
  }, [applications.length, currentIndex])

  const goToPrevious = useCallback(() => {
    setCurrentIndex((prev) => Math.max(0, prev - 1))
  }, [])

  const goToNext = useCallback(() => {
    setCurrentIndex((prev) => Math.min(applications.length - 1, prev + 1))
  }, [applications.length])

  const currentApp = applications[currentIndex]

  return (
    <div
      ref={columnRef}
      className={clsx(
        'kanban-column flex flex-col',
        'glass-panel',
        isActive && 'drag-over',
        'transition-all duration-200',
        !isExpanded && 'kanban-column-collapsed'
      )}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div className="kanban-column-header">
        <Card variant="glass-subtle" className="border-0 shadow-none border-b border-white/40">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <span className="text-2xl">{config.icon}</span>
                <CardTitle className="text-lg font-semibold text-[var(--text-primary)]">{title}</CardTitle>
                <Badge variant={config.badgeVariant} className="text-xs font-medium">
                  {applications.length}
                </Badge>
              </div>
              {onToggle && (
                <button
                  type="button"
                  onClick={onToggle}
                  className="p-1.5 rounded-lg transition-all flex-shrink-0"
                  style={{
                    color: 'var(--text-tertiary)',
                    background: 'transparent'
                  }}
                  aria-label={isExpanded ? `Collapse ${title}` : `Expand ${title}`}
                  title={isExpanded ? `Collapse ${title}` : `Expand ${title}`}
                >
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 transition-transform duration-200" />
                  ) : (
                    <ChevronRight className="h-4 w-4 transition-transform duration-200 rotate-90" />
                  )}
                </button>
              )}
            </div>
            <p className="text-xs mt-1" style={{ color: 'var(--text-tertiary)' }}>{config.description}</p>
          </CardHeader>
        </Card>
      </div>
      <div
        ref={contentRef}
        className="kanban-column-content flex-1 overflow-hidden min-h-0 flex flex-col transition-all duration-300 ease-in-out"
        style={{
          maxHeight: isExpanded ? 'none' : '0',
          opacity: isExpanded ? 1 : 0,
          paddingTop: isExpanded ? 'var(--space-3)' : '0',
          paddingBottom: isExpanded ? 'var(--space-3)' : '0',
          pointerEvents: isExpanded ? 'auto' : 'none',
        }}
      >
        {isExpanded && (
          <>
            {applications.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full flex-1" style={{ color: 'var(--text-muted)' }}>
                <span className="text-4xl mb-2">{config.icon}</span>
                <p className="text-sm">No applications</p>
              </div>
            ) : (
              <>
                {/* Single Job Card */}
                <div className="flex-1 overflow-y-auto min-h-0 pr-1">
                  <JobCard
                    key={currentApp.id}
                    application={currentApp}
                    savedJob={savedJobMap.get(currentApp.job_id)}
                    onDragStart={onDragStart}
                    onDragEnd={onDragEnd}
                    onStatusChange={onStatusChange}
                    onGenerateDocs={onGenerateDocs}
                    onSubmit={onSubmit}
                    onViewDetails={onViewDetails}
                  />
                </div>

                {/* Pagination Controls */}
                <div className="kanban-pagination flex items-center justify-between p-3 border-t border-white/40 flex-shrink-0">
                  <button
                    type="button"
                    onClick={goToPrevious}
                    disabled={currentIndex === 0}
                    className="pagination-btn p-2 rounded-lg transition-colors flex items-center gap-1.5"
                    style={{
                      color: currentIndex === 0 ? 'var(--text-muted)' : 'var(--text-primary)',
                      background: currentIndex === 0 ? 'transparent' : 'var(--glass-white)',
                      opacity: currentIndex === 0 ? 0.5 : 1,
                      cursor: currentIndex === 0 ? 'not-allowed' : 'pointer',
                    }}
                    aria-label="Previous job"
                    title="Previous job"
                  >
                    <ChevronLeft className="h-4 w-4" />
                    <span className="text-sm font-medium">Previous</span>
                  </button>

                  <div className="pagination-indicator text-center flex-1 px-4">
                    <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
                      {applications.length > 0 ? currentIndex + 1 : 0} / {applications.length}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={goToNext}
                    disabled={currentIndex >= applications.length - 1}
                    className="pagination-btn p-2 rounded-lg transition-colors flex items-center gap-1.5"
                    style={{
                      color: currentIndex >= applications.length - 1 ? 'var(--text-muted)' : 'var(--text-primary)',
                      background: currentIndex >= applications.length - 1 ? 'transparent' : 'var(--glass-white)',
                      opacity: currentIndex >= applications.length - 1 ? 0.5 : 1,
                      cursor: currentIndex >= applications.length - 1 ? 'not-allowed' : 'pointer',
                    }}
                    aria-label="Next job"
                    title="Next job"
                  >
                    <span className="text-sm font-medium">Next</span>
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}