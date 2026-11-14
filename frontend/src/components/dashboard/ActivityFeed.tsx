import { Clock, FileText, Send, Briefcase, Award, CheckCircle } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '../ui/Card'
import { formatDistanceToNow, parseISO } from 'date-fns'
import { clsx } from 'clsx'
import type { Application, SavedJob, GeneratedDocument } from '../../types'

interface ActivityItem {
  id: string
  type: 'application_created' | 'application_submitted' | 'application_status_changed' | 'document_generated' | 'job_saved' | 'job_ranked' | 'interview_scheduled' | 'interview_completed'
  title: string
  description: string
  timestamp: string
  metadata?: Record<string, unknown>
  entityId: string
  entityType: 'application' | 'job' | 'document'
}

function getActivityIcon(type: ActivityItem['type']) {
  const icons: Record<ActivityItem['type'], React.ReactNode> = {
    application_created: <FileText className="h-4 w-4 text-blue-500" />,
    application_submitted: <Send className="h-4 w-4 text-green-500" />,
    application_status_changed: <Briefcase className="h-4 w-4 text-purple-500" />,
    document_generated: <FileText className="h-4 w-4 text-indigo-500" />,
    job_saved: <Briefcase className="h-4 w-4 text-gray-500" />,
    job_ranked: <Award className="h-4 w-4 text-yellow-500" />,
    interview_scheduled: <Clock className="h-4 w-4 text-pink-500" />,
    interview_completed: <CheckCircle className="h-4 w-4 text-green-500" />,
  }
  return icons[type]
}

function getActivityColor(type: ActivityItem['type']) {
  const colors: Record<ActivityItem['type'], string> = {
    application_created: 'bg-blue-100 text-blue-700',
    application_submitted: 'bg-green-100 text-green-700',
    application_status_changed: 'bg-purple-100 text-purple-700',
    document_generated: 'bg-indigo-100 text-indigo-700',
    job_saved: 'bg-gray-100 text-gray-700',
    job_ranked: 'bg-yellow-100 text-yellow-700',
    interview_scheduled: 'bg-pink-100 text-pink-700',
    interview_completed: 'bg-green-100 text-green-700',
  }
  return colors[type]
}

export function ActivityFeed({
  applications = [],
  savedJobs = [],
  documents = [],
  limit = 20,
}: {
  applications?: Application[]
  savedJobs?: SavedJob[]
  documents?: GeneratedDocument[]
  limit?: number
}) {
  // Build unified activity feed
  const activities: ActivityItem[] = []

  // Application activities
  applications.forEach((app) => {
    activities.push({
      id: `app-created-${app.id}`,
      type: 'application_created',
      title: 'Application Created',
      description: `Applied to ${app.job?.title || 'Unknown'} at ${app.job?.company || 'Unknown'}`,
      timestamp: app.created_at,
      entityId: app.id,
      entityType: 'application',
      metadata: { status: app.status },
    })

    if (app.submitted_at) {
      activities.push({
        id: `app-submitted-${app.id}`,
        type: 'application_submitted',
        title: 'Application Submitted',
        description: `Submitted to ${app.job?.title || 'Unknown'} at ${app.job?.company || 'Unknown'}`,
        timestamp: app.submitted_at,
        entityId: app.id,
        entityType: 'application',
      })
    }

    if (app.interview_date) {
      activities.push({
        id: `interview-${app.id}`,
        type: 'interview_scheduled',
        title: 'Interview Scheduled',
        description: `Interview for ${app.job?.title || 'Unknown'} at ${app.job?.company || 'Unknown'}`,
        timestamp: app.interview_date,
        entityId: app.id,
        entityType: 'application',
      })
    }

    // Status changes would need history - using updated_at as proxy
    if (app.updated_at !== app.created_at && app.status !== 'draft') {
      activities.push({
        id: `status-${app.id}`,
        type: 'application_status_changed',
        title: `Status Changed to ${app.status.replace('_', ' ')}`,
        description: `${app.job?.title || 'Unknown'} at ${app.job?.company || 'Unknown'}`,
        timestamp: app.updated_at,
        entityId: app.id,
        entityType: 'application',
        metadata: { status: app.status },
      })
    }
  })

  // Saved job activities
  savedJobs.forEach((job) => {
    activities.push({
      id: `job-saved-${job.id}`,
      type: 'job_saved',
      title: 'Job Saved',
      description: `Saved ${job.job?.title || 'Unknown'} at ${job.job?.company || 'Unknown'}`,
      timestamp: job.created_at,
      entityId: job.id,
      entityType: 'job',
    })

    if (job.overall_score !== null && job.updated_at !== job.created_at) {
      activities.push({
        id: `job-ranked-${job.id}`,
        type: 'job_ranked',
        title: 'Job Ranked',
        description: `${job.job?.title || 'Unknown'} scored ${job.overall_score}% (${job.verdict?.replace('_', ' ') || 'N/A'})`,
        timestamp: job.updated_at,
        entityId: job.id,
        entityType: 'job',
      })
    }
  })

  // Document activities
  documents.forEach((doc) => {
    const typeLabel = doc.document_type === 'cv' ? 'CV' : doc.document_type === 'cover_letter' ? 'Cover Letter' : 'Interview Prep'
    activities.push({
      id: `doc-${doc.id}`,
      type: 'document_generated',
      title: `${typeLabel} Generated`,
      description: doc.application_id ? `For application ${doc.application_id.slice(0, 8)}` : 'Standalone document',
      timestamp: doc.created_at,
      entityId: doc.id,
      entityType: 'document',
    })
  })

  // Sort by timestamp descending
  activities.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())

  const displayActivities = activities.slice(0, limit)

  if (displayActivities.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <Clock className="h-12 w-12 mx-auto text-gray-300 mb-3" />
          <h3 className="text-lg font-medium text-gray-900 mb-1">No activity yet</h3>
          <p className="text-gray-500">Your job search activity will appear here</p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent Activity</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {displayActivities.map((activity) => (
            <div key={activity.id} className="flex gap-3">
              <div className={clsx('flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center', getActivityColor(activity.type))}>
                {getActivityIcon(activity.type)}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-gray-900">{activity.title}</p>
                  <span className="text-xs text-gray-400 whitespace-nowrap">
                    {formatDistanceToNow(parseISO(activity.timestamp), { addSuffix: true })}
                  </span>
                </div>
                <p className="text-sm text-gray-500 mt-0.5">{activity.description}</p>
                {activity.metadata && Object.keys(activity.metadata).length > 0 && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    {Object.entries(activity.metadata).map(([key, value]) => (
                      <span key={key} className="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded">
                        {key}: {String(value)}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}