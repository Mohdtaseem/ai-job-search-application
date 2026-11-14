import { Card, CardHeader, CardTitle, CardContent } from '../ui/Card'
import { clsx } from 'clsx'
import type { Application } from '../../types'

interface PipelineFunnelProps {
  applications: Application[]
}

const PIPELINE_STAGES: Array<{ status: Application['status']; label: string; color: string; bgColor: string }> = [
  { status: 'draft', label: 'Draft', color: 'text-gray-700', bgColor: 'bg-gray-100' },
  { status: 'ready_to_send', label: 'Ready to Send', color: 'text-blue-700', bgColor: 'bg-blue-100' },
  { status: 'submitted', label: 'Submitted', color: 'text-green-700', bgColor: 'bg-green-100' },
  { status: 'interview', label: 'Interview', color: 'text-purple-700', bgColor: 'bg-purple-100' },
  { status: 'offer', label: 'Offer', color: 'text-yellow-700', bgColor: 'bg-yellow-100' },
  { status: 'rejected', label: 'Rejected', color: 'text-red-700', bgColor: 'bg-red-100' },
  { status: 'withdrawn', label: 'Withdrawn', color: 'text-gray-700', bgColor: 'bg-gray-100' },
]

export function PipelineFunnel({ applications }: PipelineFunnelProps) {
  // Count applications per stage
  const stageCounts = PIPELINE_STAGES.map((stage) => ({
    ...stage,
    count: applications.filter((a) => a.status === stage.status).length,
  }))

  // Calculate conversion rates
  const totalApplications = applications.length
  const submittedCount = applications.filter((a) =>
    ['submitted', 'interview', 'offer', 'rejected'].includes(a.status)
  ).length
  const interviewCount = applications.filter((a) =>
    ['interview', 'offer'].includes(a.status)
  ).length
  const offerCount = applications.filter((a) => a.status === 'offer').length

  const submissionRate = totalApplications > 0 ? Math.round((submittedCount / totalApplications) * 100) : 0
  const interviewRate = submittedCount > 0 ? Math.round((interviewCount / submittedCount) * 100) : 0
  const offerRate = interviewCount > 0 ? Math.round((offerCount / interviewCount) * 100) : 0

  // Find max count for bar width scaling
  const maxCount = Math.max(...stageCounts.map((s) => s.count), 1)

  return (
    <div className="space-y-6">
      {/* Funnel Visualization */}
      <Card>
        <CardHeader>
          <CardTitle>Application Pipeline</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {stageCounts.map((stage, index) => {
              const width = maxCount > 0 ? (stage.count / maxCount) * 100 : 0

              return (
                <div key={stage.status} className="relative">
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center gap-2 min-w-[140px]">
                      <div className={clsx('w-3 h-3 rounded-full', stage.bgColor)} />
                      <span className={clsx('font-medium text-sm', stage.color)}>{stage.label}</span>
                    </div>
                    <div className="flex items-center gap-4 text-sm">
                      <span className="font-bold text-gray-900 w-12 text-right">{stage.count}</span>
                      {index < stageCounts.length - 1 && stageCounts[index + 1].count > 0 && (
                        <span className="text-gray-500">
                          → {Math.round((stageCounts[index + 1].count / stage.count) * 100)}%
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="h-8 bg-gray-100 rounded-full overflow-hidden relative">
                    <div
                      className={clsx('h-full rounded-full transition-all duration-300', stage.bgColor.replace('bg-', 'bg-'))}
                      style={{ width: `${width}%` }}
                    />
                    {stage.count > 0 && width > 15 && (
                      <span className="absolute left-2 top-1/2 -translate-y-1/2 text-xs font-medium text-white">
                        {stage.count}
                      </span>
                    )}
                    {stage.count > 0 && width <= 15 && (
                      <span className="absolute left-full ml-2 top-1/2 -translate-y-1/2 text-xs font-medium text-gray-700">
                        {stage.count}
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {/* Conversion Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Submission Rate"
          value={`${submissionRate}%`}
          description={`${submittedCount} of ${totalApplications} applications submitted`}
          icon="📤"
          color="blue"
        />
        <MetricCard
          title="Interview Rate"
          value={`${interviewRate}%`}
          description={`${interviewCount} of ${submittedCount} submissions got interviews`}
          icon="🎤"
          color="purple"
        />
        <MetricCard
          title="Offer Rate"
          value={`${offerRate}%`}
          description={`${offerCount} of ${interviewCount} interviews resulted in offers`}
          icon="🎉"
          color="yellow"
        />
      </div>

      {/* Time Metrics */}
      <Card>
        <CardHeader>
          <CardTitle>Time Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <TimeMetric
              label="Avg Days to Submit"
              value={calculateAvgDaysToSubmit(applications)}
            />
            <TimeMetric
              label="Avg Days to Interview"
              value={calculateAvgDaysToInterview(applications)}
            />
            <TimeMetric
              label="Avg Days to Offer"
              value={calculateAvgDaysToOffer(applications)}
            />
            <TimeMetric
              label="Active Applications"
              value={applications.filter((a) => ['draft', 'ready_to_send', 'submitted', 'interview'].includes(a.status)).length}
            />
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function MetricCard({ title, value, description, icon, color }: { title: string; value: string; description: string; icon: string; color: string }) {
  const colorMap: Record<string, string> = {
    blue: 'bg-blue-50 text-blue-700 border-blue-200',
    purple: 'bg-purple-50 text-purple-700 border-purple-200',
    yellow: 'bg-yellow-50 text-yellow-700 border-yellow-200',
    green: 'bg-green-50 text-green-700 border-green-200',
    gray: 'bg-gray-50 text-gray-700 border-gray-200',
  }

  return (
    <Card className={clsx('border', colorMap[color])}>
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <div className={clsx('w-10 h-10 rounded-lg flex items-center justify-center text-2xl', colorMap[color].replace('bg-', 'bg-').replace('text-', 'text-').replace('border-', 'border-'))}>
            {icon}
          </div>
          <div>
            <p className="text-2xl font-bold text-gray-900">{value}</p>
            <p className="text-sm font-medium text-gray-700">{title}</p>
            <p className="text-xs text-gray-500 mt-1">{description}</p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

function TimeMetric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="text-center p-4 bg-gray-50 rounded-lg">
      <p className="text-3xl font-bold text-gray-900">{value}</p>
      <p className="text-sm text-gray-500">{label}</p>
    </div>
  )
}

function calculateAvgDaysToSubmit(apps: Application[]): string {
  const submittedApps = apps.filter((a) => a.submitted_at && a.created_at)
  if (submittedApps.length === 0) return '—'

  const totalDays = submittedApps.reduce((sum, app) => {
    const created = new Date(app.created_at)
    const submitted = new Date(app.submitted_at!)
    return sum + (submitted.getTime() - created.getTime()) / (1000 * 60 * 60 * 24)
  }, 0)

  return (totalDays / submittedApps.length).toFixed(1)
}

function calculateAvgDaysToInterview(apps: Application[]): string {
  const interviewApps = apps.filter((a) => a.interview_date && a.submitted_at)
  if (interviewApps.length === 0) return '—'

  const totalDays = interviewApps.reduce((sum, app) => {
    const submitted = new Date(app.submitted_at!)
    const interview = new Date(app.interview_date!)
    return sum + (interview.getTime() - submitted.getTime()) / (1000 * 60 * 60 * 24)
  }, 0)

  return (totalDays / interviewApps.length).toFixed(1)
}

function calculateAvgDaysToOffer(apps: Application[]): string {
  const offerApps = apps.filter((a) => a.status === 'offer' && a.submitted_at && a.updated_at)
  if (offerApps.length === 0) return '—'

  const totalDays = offerApps.reduce((sum, app) => {
    const submitted = new Date(app.submitted_at!)
    const offer = new Date(app.updated_at)
    return sum + (offer.getTime() - submitted.getTime()) / (1000 * 60 * 60 * 24)
  }, 0)

  return (totalDays / offerApps.length).toFixed(1)
}