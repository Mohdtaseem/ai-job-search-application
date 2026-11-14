import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, autoApplyApi } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Select } from '../components/ui/Select'
import { Plus, Trash2, Loader2, CheckCircle, AlertCircle, Zap, Shield, ListChecks, X, Send, Search, Filter, ChevronLeft, ChevronRight, Eye, ExternalLink, FileText, AlertTriangle, Info, Clock3, TrendingUp } from 'lucide-react'
import { toast } from 'react-hot-toast'
import type { AutoApplySettings, AutoApplySettingsUpdate, AutoApplyLog, AutoApplyStats, AutoApplyStatus, PreparedApplication } from '../types'

const settingsSchema = z.object({
  auto_apply_enabled: z.boolean(),
  min_overall_score: z.number().min(0).max(100),
  min_technical_score: z.number().min(0).max(100),
  min_experience_score: z.number().min(0).max(100),
  require_location_match: z.boolean(),
  require_employment_type_match: z.boolean(),
  require_visa_sponsorship: z.boolean(),
  excluded_keywords: z.array(z.string()),
  excluded_companies: z.array(z.string()),
  excluded_portals: z.array(z.string()),
  auto_generate_cv: z.boolean(),
  auto_generate_cover_letter: z.boolean(),
  auto_generate_interview_prep: z.boolean(),
  max_applications_per_day: z.number().min(1).max(100),
  max_applications_per_week: z.number().min(1).max(500),
  require_manual_review_for_unsupported_portals: z.boolean(),
  skip_jobs_with_captcha: z.boolean(),
  skip_jobs_with_legal_declarations: z.boolean(),
  skip_jobs_missing_mandatory_fields: z.boolean(),
})

type SettingsForm = z.infer<typeof settingsSchema>

const statusLabels: Record<AutoApplyLog['status'], string> = {
  pending: 'Pending',
  eligibility_check: 'Checking Eligibility',
  eligible: 'Eligible',
  documents_generating: 'Generating Documents',
  documents_ready: 'Documents Ready',
  prepared: 'Prepared',
  awaiting_user_review: 'Awaiting Review',
  ready_to_submit: 'Ready to Submit',
  submitting: 'Submitting',
  submitted: 'Submitted',
  manual_action_required: 'Manual Action Required',
  failed: 'Failed',
  skipped: 'Skipped',
}

const statusVariants: Record<AutoApplyLog['status'], string> = {
  pending: 'badge-slate',
  eligibility_check: 'badge-blue',
  eligible: 'badge-green',
  documents_generating: 'badge-yellow',
  documents_ready: 'badge-green',
  prepared: 'badge-purple',
  awaiting_user_review: 'badge-purple',
  ready_to_submit: 'badge-blue',
  submitting: 'badge-blue',
  submitted: 'badge-green',
  manual_action_required: 'badge-orange',
  failed: 'badge-red',
  skipped: 'badge-slate',
}

const formatDate = (dateStr: string | null) => {
  if (!dateStr) return 'N/A'
  return new Date(dateStr).toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function AutoApplySettingsPage() {
  const [settings, setSettings] = useState<AutoApplySettings | null>(null)
  const [logs, setLogs] = useState<AutoApplyLog[]>([])
  const [prepared, setPrepared] = useState<PreparedApplication[]>([])
  const [stats, setStats] = useState<AutoApplyStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [logsLoading, setLogsLoading] = useState(false)
  const [preparedLoading, setPreparedLoading] = useState(false)
  const [statsLoading, setStatsLoading] = useState(false)
  const [activeTab, setActiveTab] = useState<'settings' | 'logs' | 'prepared' | 'stats'>('settings')

  // Review queue state
  const [preparedFilters, setPreparedFilters] = useState<{
    status: string
    atsProvider: string
    eligibility: string
    search: string
    page: number
  }>({
    status: '',
    atsProvider: '',
    eligibility: '',
    search: '',
    page: 1,
  })
  const [preparedPage, setPreparedPage] = useState(1)
  const [preparedPageSize, setPreparedPageSize] = useState(10)
  const [selectedPrepared, setSelectedPrepared] = useState<PreparedApplication | null>(null)
  const [reviewModalOpen, setReviewModalOpen] = useState(false)
  const [submitting, setSubmitting] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<SettingsForm>({
    resolver: zodResolver(settingsSchema),
    defaultValues: {
      auto_apply_enabled: false,
      min_overall_score: 70,
      min_technical_score: 60,
      min_experience_score: 50,
      require_location_match: true,
      require_employment_type_match: true,
      require_visa_sponsorship: false,
      excluded_keywords: [],
      excluded_companies: [],
      excluded_portals: [],
      auto_generate_cv: true,
      auto_generate_cover_letter: true,
      auto_generate_interview_prep: false,
      max_applications_per_day: 10,
      max_applications_per_week: 50,
      require_manual_review_for_unsupported_portals: true,
      skip_jobs_with_captcha: true,
      skip_jobs_with_legal_declarations: true,
      skip_jobs_missing_mandatory_fields: true,
    },
  })

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [settingsRes, statsRes] = await Promise.all([
          api.get('/auto-apply/settings'),
          api.get('/auto-apply/stats'),
        ])
        setSettings(settingsRes.data)
        setStats(statsRes.data)

        if (settingsRes.data) {
          setValue('auto_apply_enabled', settingsRes.data.auto_apply_enabled)
          setValue('min_overall_score', settingsRes.data.min_overall_score)
          setValue('min_technical_score', settingsRes.data.min_technical_score)
          setValue('min_experience_score', settingsRes.data.min_experience_score)
          setValue('require_location_match', settingsRes.data.require_location_match)
          setValue('require_employment_type_match', settingsRes.data.require_employment_type_match)
          setValue('require_visa_sponsorship', settingsRes.data.require_visa_sponsorship)
          setValue('excluded_keywords', settingsRes.data.excluded_keywords || [])
          setValue('excluded_companies', settingsRes.data.excluded_companies || [])
          setValue('excluded_portals', settingsRes.data.excluded_portals || [])
          setValue('auto_generate_cv', settingsRes.data.auto_generate_cv)
          setValue('auto_generate_cover_letter', settingsRes.data.auto_generate_cover_letter)
          setValue('auto_generate_interview_prep', settingsRes.data.auto_generate_interview_prep)
          setValue('max_applications_per_day', settingsRes.data.max_applications_per_day)
          setValue('max_applications_per_week', settingsRes.data.max_applications_per_week)
          setValue('require_manual_review_for_unsupported_portals', settingsRes.data.require_manual_review_for_unsupported_portals)
          setValue('skip_jobs_with_captcha', settingsRes.data.skip_jobs_with_captcha)
          setValue('skip_jobs_with_legal_declarations', settingsRes.data.skip_jobs_with_legal_declarations)
          setValue('skip_jobs_missing_mandatory_fields', settingsRes.data.skip_jobs_missing_mandatory_fields)
        }
      } catch (error) {
        console.error('Failed to fetch settings:', error)
        toast.error('Failed to load settings')
      } finally {
        setLoading(false)
      }
    }

    fetchData()
  }, [setValue])

  const fetchLogs = async () => {
    setLogsLoading(true)
    try {
      const response = await autoApplyApi.getLogs()
      setLogs(response.data)
    } catch (error) {
      console.error('Failed to fetch logs:', error)
      toast.error('Failed to load logs')
    } finally {
      setLogsLoading(false)
    }
  }

  const fetchStats = async () => {
    setStatsLoading(true)
    try {
      const response = await autoApplyApi.getStats()
      setStats(response.data)
    } catch (error) {
      console.error('Failed to fetch stats:', error)
      toast.error('Failed to load stats')
    } finally {
      setStatsLoading(false)
    }
  }

  const fetchPrepared = async () => {
    setPreparedLoading(true)
    try {
      const response = await autoApplyApi.getPrepared()
      setPrepared(response.data)
    } catch (error) {
      console.error('Failed to fetch prepared applications:', error)
      toast.error('Failed to load prepared applications')
    } finally {
      setPreparedLoading(false)
    }
  }

  // Filter and paginate prepared applications
  const filteredPrepared = prepared.filter((app: any) => {
    if (preparedFilters.status && app.status !== preparedFilters.status) return false
    if (preparedFilters.atsProvider && app.portal_provider !== preparedFilters.atsProvider) return false
    if (preparedFilters.eligibility) {
      const eligible = app.eligibility_passed === true
      if (preparedFilters.eligibility === 'passed' && !eligible) return false
      if (preparedFilters.eligibility === 'failed' && eligible) return false
    }
    if (preparedFilters.search) {
      const searchLower = preparedFilters.search.toLowerCase()
      const jobTitle = (app.job_title || '').toLowerCase()
      const company = (app.company || '').toLowerCase()
      const portalProvider = (app.portal_provider || '').toLowerCase()
      if (!jobTitle.includes(searchLower) && !company.includes(searchLower) && !portalProvider.includes(searchLower)) {
        return false
      }
    }
    return true
  })

  const paginatedPrepared = filteredPrepared.slice(
    (preparedPage - 1) * preparedPageSize,
    preparedPage * preparedPageSize
  )

  const totalPreparedPages = Math.ceil(filteredPrepared.length / preparedPageSize)

  const uniqueAtsProviders = [...new Set(prepared.map((app: any) => app.portal_provider).filter(Boolean))] as string[]

  const openReviewModal = (app: any) => {
    setSelectedPrepared(app)
    setReviewModalOpen(true)
  }

  const closeReviewModal = () => {
    setReviewModalOpen(false)
    setSelectedPrepared(null)
  }

  const handleConfirmSubmit = async (logId: string) => {
    setSubmitting(logId)
    try {
      const response = await autoApplyApi.confirmSubmit(logId)
      toast.success(response.data.message || 'Submission confirmed')
      fetchPrepared()
      fetchLogs()
      closeReviewModal()
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to confirm submission'
      toast.error(message)
    } finally {
      setSubmitting(null)
    }
  }

  const onSubmit = async (data: SettingsForm) => {
    setSaving(true)
    try {
      const payload: AutoApplySettingsUpdate = {
        auto_apply_enabled: data.auto_apply_enabled,
        min_overall_score: data.min_overall_score,
        min_technical_score: data.min_technical_score,
        min_experience_score: data.min_experience_score,
        require_location_match: data.require_location_match,
        require_employment_type_match: data.require_employment_type_match,
        require_visa_sponsorship: data.require_visa_sponsorship,
        excluded_keywords: data.excluded_keywords,
        excluded_companies: data.excluded_companies,
        excluded_portals: data.excluded_portals,
        auto_generate_cv: data.auto_generate_cv,
        auto_generate_cover_letter: data.auto_generate_cover_letter,
        auto_generate_interview_prep: data.auto_generate_interview_prep,
        max_applications_per_day: data.max_applications_per_day,
        max_applications_per_week: data.max_applications_per_week,
        require_manual_review_for_unsupported_portals: data.require_manual_review_for_unsupported_portals,
        skip_jobs_with_captcha: data.skip_jobs_with_captcha,
        skip_jobs_with_legal_declarations: data.skip_jobs_with_legal_declarations,
        skip_jobs_missing_mandatory_fields: data.skip_jobs_missing_mandatory_fields,
      }

      const wasEnabled = settings?.auto_apply_enabled || false
      await api.patch('/auto-apply/settings', payload)
      toast.success(
        data.auto_apply_enabled && !wasEnabled
          ? 'Auto-apply enabled. Profile-based job discovery has started.'
          : 'Settings saved successfully'
      )

      // Refresh settings
      const response = await api.get('/auto-apply/settings')
      setSettings(response.data)
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to save settings'
      toast.error(message)
    } finally {
      setSaving(false)
    }
  }

  const handleRetry = async (logId: string) => {
    try {
      await autoApplyApi.retry(logId)
      toast.success('Retry queued')
      fetchLogs()
    } catch (error) {
      toast.error('Failed to retry')
    }
  }

  const addArrayItem = (field: keyof SettingsForm, item: string) => {
    const current = (watch(field) as string[]) || []
    setValue(field, [...current, item])
  }

  const removeArrayItem = (field: keyof SettingsForm, index: number) => {
    const current = (watch(field) as string[]) || []
    setValue(field, current.filter((_: string, i: number) => i !== index))
  }

  const renderArrayField = (
    field: keyof SettingsForm,
    label: string,
    placeholder: string,
    helpText?: string
  ) => {
    const values = (watch(field) as string[]) || []
    return (
      <div>
        <label className="label-base">{label}</label>
        <div className="space-y-2">
          {values.map((value, index) => (
            <div key={index} className="flex gap-2">
              <Input
                value={value}
                onChange={(e) => {
                  const current = (watch(field) as string[]) || []
                  current[index] = e.target.value
                  setValue(field, [...current])
                }}
                placeholder={placeholder}
              />
              <Button type="button" variant="ghost" size="sm" onClick={() => removeArrayItem(field, index)}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
          <Button type="button" variant="outline" size="sm" onClick={() => addArrayItem(field, '')}>
            <Plus className="h-4 w-4 mr-1" /> Add
          </Button>
          {helpText && <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{helpText}</p>}
        </div>
      </div>
    )
  }

  if (loading) {
    return (
      <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
        <div className="flex items-center justify-center h-64">
          <div className="loading-spinner" />
        </div>
      </div>
    )
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Auto-Apply Settings</h1>
            <p className="page-description">Configure automatic job application pipeline</p>
          </div>
          <div className="flex items-center gap-2">
            {settings?.auto_apply_enabled ? (
              <Badge variant="green" className="gap-1">
                <CheckCircle className="h-3 w-3" /> Auto-Apply Enabled
              </Badge>
            ) : (
              <Badge variant="slate" className="gap-1">
                <X className="h-3 w-3" /> Auto-Apply Disabled
              </Badge>
            )}
          </div>
        </div>

        {/* Tabs */}
        <div className="tabs-list" role="tablist">
          <button
            onClick={() => setActiveTab('settings')}
            className={`tabs-trigger ${activeTab === 'settings' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'settings'}
          >
            Settings
          </button>
          <button
            onClick={() => {
              setActiveTab('prepared')
              if (prepared.length === 0) fetchPrepared()
            }}
            className={`tabs-trigger ${activeTab === 'prepared' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'prepared'}
          >
            Prepared ({prepared.length})
          </button>
          <button
            onClick={() => {
              setActiveTab('logs')
              if (logs.length === 0) fetchLogs()
            }}
            className={`tabs-trigger ${activeTab === 'logs' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'logs'}
          >
            Logs ({stats?.total_processed || 0})
          </button>
          <button
            onClick={() => {
              setActiveTab('stats')
              if (!stats) fetchStats()
            }}
            className={`tabs-trigger ${activeTab === 'stats' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'stats'}
          >
            Statistics
          </button>
        </div>

        {activeTab === 'settings' && (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Enable Auto-Apply</CardTitle>
                <CardDescription>Master switch to enable or disable automatic job applications</CardDescription>
              </CardHeader>
              <CardContent>
                <label className="flex items-center gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={watch('auto_apply_enabled')}
                    onChange={(e) => setValue('auto_apply_enabled', e.target.checked)}
                    className="w-5 h-5 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                  />
                  <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>Enable automatic job applications</span>
                </label>
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Score Thresholds</CardTitle>
                <CardDescription>Minimum scores required for a job to be considered for auto-apply</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="form-row-3">
                  <Input
                    label="Minimum Overall Score"
                    type="number"
                    min="0"
                    max="100"
                    error={errors.min_overall_score?.message}
                    {...register('min_overall_score', { valueAsNumber: true })}
                  />
                  <Input
                    label="Minimum Technical Score"
                    type="number"
                    min="0"
                    max="100"
                    error={errors.min_technical_score?.message}
                    {...register('min_technical_score', { valueAsNumber: true })}
                  />
                  <Input
                    label="Minimum Experience Score"
                    type="number"
                    min="0"
                    max="100"
                    error={errors.min_experience_score?.message}
                    {...register('min_experience_score', { valueAsNumber: true })}
                  />
                </div>
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Eligibility Filters</CardTitle>
                  <Zap className="h-5 w-5" style={{ color: 'var(--accent-yellow)' }} />
                </div>
                <CardDescription>Configure which jobs pass the eligibility check</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('require_location_match')}
                      onChange={(e) => setValue('require_location_match', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Require location match</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('require_employment_type_match')}
                      onChange={(e) => setValue('require_employment_type_match', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Require employment type match</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('require_visa_sponsorship')}
                      onChange={(e) => setValue('require_visa_sponsorship', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Require visa sponsorship</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('skip_jobs_with_captcha')}
                      onChange={(e) => setValue('skip_jobs_with_captcha', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Skip jobs with CAPTCHA</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('skip_jobs_with_legal_declarations')}
                      onChange={(e) => setValue('skip_jobs_with_legal_declarations', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Skip jobs with legal declarations</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('skip_jobs_missing_mandatory_fields')}
                      onChange={(e) => setValue('skip_jobs_missing_mandatory_fields', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Skip jobs missing mandatory fields</span>
                  </label>
                </div>
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Exclusion Lists</CardTitle>
                  <Shield className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} />
                </div>
                <CardDescription>Jobs matching these criteria will be automatically skipped</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                {renderArrayField(
                  'excluded_keywords',
                  'Excluded Keywords',
                  'e.g., internship, junior, commission',
                  'Jobs containing these keywords in title/description will be skipped'
                )}
                {renderArrayField(
                  'excluded_companies',
                  'Excluded Companies',
                  'e.g., Company Name',
                  'Jobs from these companies will be skipped'
                )}
                {renderArrayField(
                  'excluded_portals',
                  'Excluded Portals',
                  'e.g., linkedin, indeed, glassdoor',
                  'Jobs from these portals will be skipped'
                )}
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Document Generation</CardTitle>
                  <ListChecks className="h-5 w-5" style={{ color: 'var(--accent-green)' }} />
                </div>
                <CardDescription>Automatically generate documents for eligible jobs</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('auto_generate_cv')}
                      onChange={(e) => setValue('auto_generate_cv', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Auto-generate CV</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('auto_generate_cover_letter')}
                      onChange={(e) => setValue('auto_generate_cover_letter', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Auto-generate Cover Letter</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('auto_generate_interview_prep')}
                      onChange={(e) => setValue('auto_generate_interview_prep', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Auto-generate Interview Prep</span>
                  </label>
                </div>
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Rate Limits & Safety</CardTitle>
                <CardDescription>Configure daily/weekly limits and safety checks</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="form-row">
                  <Input
                    label="Max Applications Per Day"
                    type="number"
                    min="1"
                    max="100"
                    error={errors.max_applications_per_day?.message}
                    {...register('max_applications_per_day', { valueAsNumber: true })}
                  />
                  <Input
                    label="Max Applications Per Week"
                    type="number"
                    min="1"
                    max="500"
                    error={errors.max_applications_per_week?.message}
                    {...register('max_applications_per_week', { valueAsNumber: true })}
                  />
                </div>
                <div className="pt-4 border-t" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={watch('require_manual_review_for_unsupported_portals')}
                      onChange={(e) => setValue('require_manual_review_for_unsupported_portals', e.target.checked)}
                      className="w-4 h-4 accent-blue border-input rounded focus:ring-2 focus:ring-accent-blue/20"
                    />
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Require manual review for unsupported portals</span>
                  </label>
                  <p className="mt-2 pl-6 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    Connected, authorized submission providers can submit automatically. Jobs without a supported provider wait for your review.
                  </p>
                </div>
              </CardContent>
            </Card>

            <CardFooter className="flex justify-end">
              <Button type="submit" loading={saving} size="lg">
                Save Settings
              </Button>
            </CardFooter>
          </form>
        )}

        {activeTab === 'logs' && (
          <Card variant="glass-panel">
            <CardHeader>
              <CardTitle>Auto-Apply Logs</CardTitle>
              <CardDescription>Recent automatic application attempts</CardDescription>
            </CardHeader>
            <CardContent>
              {logsLoading ? (
                <div className="flex items-center justify-center h-64">
                  <Loader2 className="h-8 w-8 animate-spin" style={{ color: 'var(--accent-blue)' }} />
                </div>
              ) : logs.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-state-icon icon-bg-slate">
                    <AlertCircle className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                  </div>
                  <h3 className="empty-state-title">No auto-apply logs yet</h3>
                  <p className="empty-state-description">Auto-apply logs will appear here when jobs are processed automatically.</p>
                  <Button variant="outline" onClick={fetchLogs}>Refresh</Button>
                </div>
              ) : (
                <div className="space-y-3">
                  {logs.map((log) => (
                    <div key={log.id} className="glass-subtle p-4 transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-3 flex-wrap">
                            <h4 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                              {log.job?.title || 'Unknown Job'}
                            </h4>
                            {log.job?.company && (
                              <span className="text-sm" style={{ color: 'var(--text-tertiary)' }}>{log.job.company}</span>
                            )}
                            <Badge variant={statusVariants[log.status] as any} className="text-xs">
                              {statusLabels[log.status]}
                            </Badge>
                          </div>
                          <div className="flex items-center gap-4 mt-2 text-xs text-gray-400 flex-wrap">
                            <span>{formatDate(log.started_at)}</span>
                            {log.job_score !== null && <span>Score: {log.job_score}/{log.min_score_threshold || '—'}</span>}
                            {log.portal_provider && <span>Portal: {log.portal_provider}</span>}
                            {log.retry_count > 0 && <span>Retries: {log.retry_count}/{log.max_retries}</span>}
                          </div>
                          {log.error_message && (
                            <p className="mt-2 text-sm alert alert-red">{log.error_message}</p>
                          )}
                          {log.eligibility_reasons.length > 0 && (
                            <p className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                              Eligibility: {log.eligibility_reasons.join(', ')}
                            </p>
                          )}
                        </div>
                        {log.status === 'failed' && log.retry_count < log.max_retries && (
                          <Button variant="ghost" size="sm" onClick={() => handleRetry(log.id)} className="text-red-600 hover:bg-red-50">
                            Retry
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {activeTab === 'prepared' && (
          <Card variant="glass-panel">
            <CardHeader>
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div>
                  <CardTitle>Prepared Applications Awaiting Review</CardTitle>
                  <CardDescription>Applications ready for your review before submission</CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4" style={{ color: 'var(--text-muted)' }} />
                    <Input
                      placeholder="Search by job title, company, or ATS..."
                      value={preparedFilters.search}
                      onChange={(e) => setPreparedFilters({ ...preparedFilters, search: e.target.value, status: '', atsProvider: '', eligibility: '' })}
                      className="pl-10 w-64"
                    />
                  </div>
                  <div className="flex gap-2">
                    <Select
                      value={preparedFilters.status}
                      onValueChange={(value: string) => setPreparedFilters({ ...preparedFilters, status: value, page: 1 })}
                      className="w-40"
                    >
                      <option value="">All Statuses</option>
                      <option value="prepared">Prepared</option>
                      <option value="awaiting_user_review">Awaiting Review</option>
                      <option value="ready_to_submit">Ready to Submit</option>
                    </Select>
                    <Select
                      value={preparedFilters.atsProvider}
                      onValueChange={(value: string) => setPreparedFilters({ ...preparedFilters, atsProvider: value, page: 1 })}
                      className="w-40"
                    >
                      <option value="">All ATS Providers</option>
                      {uniqueAtsProviders.map((provider) => (
                        <option key={provider} value={provider}>{provider}</option>
                      ))}
                    </Select>
                    <Select
                      value={preparedFilters.eligibility}
                      onValueChange={(value: string) => setPreparedFilters({ ...preparedFilters, eligibility: value, page: 1 })}
                      className="w-40"
                    >
                      <option value="">All Eligibility</option>
                      <option value="passed">Passed</option>
                      <option value="failed">Failed</option>
                    </Select>
                  </div>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              {preparedLoading ? (
                <div className="flex items-center justify-center h-64">
                  <Loader2 className="h-8 w-8 animate-spin" style={{ color: 'var(--accent-blue)' }} />
                </div>
              ) : filteredPrepared.length === 0 ? (
                <div className="empty-state">
                  {prepared.length === 0 ? (
                    <>
                      <div className="empty-state-icon icon-bg-slate">
                        <AlertCircle className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                      </div>
                      <h3 className="empty-state-title">No prepared applications</h3>
                      <p className="empty-state-description">Applications ready for review will appear here.</p>
                      <Button variant="outline" onClick={fetchPrepared}>Refresh</Button>
                    </>
                  ) : (
                    <>
                      <div className="empty-state-icon icon-bg-slate">
                        <Filter className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                      </div>
                      <h3 className="empty-state-title">No applications match your filters</h3>
                      <p className="empty-state-description">Try adjusting your filters or search terms.</p>
                      <Button variant="outline" onClick={() => setPreparedFilters({ status: '', atsProvider: '', eligibility: '', search: '', page: 1 })}>Clear Filters</Button>
                    </>
                  )}
                </div>
              ) : (
                <>
                  <div className="space-y-3">
                    {paginatedPrepared.map((app: any) => (
                      <div key={app.log_id} className="glass-subtle p-4 transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-3 flex-wrap">
                              <h4 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                                {app.job_title}
                              </h4>
                              {app.company && (
                                <span className="text-sm" style={{ color: 'var(--text-tertiary)' }}>{app.company}</span>
                              )}
                              <Badge variant={statusVariants[app.status as AutoApplyStatus] || 'slate' as any} className="text-xs">
                                {statusLabels[app.status as AutoApplyStatus] || app.status}
                              </Badge>
                              {app.portal_provider && (
                                <Badge variant="blue" className="text-xs">
                                  {app.portal_provider}
                                </Badge>
                              )}
                            </div>
                            <div className="flex items-center gap-4 mt-2 text-xs text-gray-400 flex-wrap">
                              <span>{formatDate(app.created_at)}</span>
                              {app.job_score !== undefined && app.job_score !== null && (
                                <span className={app.job_score >= (app.min_score_threshold || 0) ? 'text-green-600' : 'text-red-600'}>
                                  Score: {app.job_score}/{app.min_score_threshold || '—'}
                                </span>
                              )}
                              <span className={app.eligibility_passed === true ? 'text-green-600' : app.eligibility_passed === false ? 'text-red-600' : 'text-gray-400'}>
                                Eligibility: {app.eligibility_passed === true ? 'Passed' : app.eligibility_passed === false ? 'Failed' : 'N/A'}
                              </span>
                              {app.cv_document_id && <span className="text-green-600">CV ✓</span>}
                              {app.cover_letter_document_id && <span className="text-green-600">Cover Letter ✓</span>}
                              {!app.cv_document_id && <span className="text-red-600">CV ✗</span>}
                              {!app.cover_letter_document_id && <span className="text-red-600">Cover Letter ✗</span>}
                            </div>
                            {app.eligibility_reasons && app.eligibility_reasons.length > 0 && (
                              <p className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                                Eligibility: {app.eligibility_reasons.slice(0, 3).join(', ')}{app.eligibility_reasons.length > 3 ? ` +${app.eligibility_reasons.length - 3} more` : ''}
                              </p>
                            )}
                            {app.job_url && (
                              <a href={app.job_url} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm underline" style={{ color: 'var(--accent-blue)' }}>
                                View Job Posting
                              </a>
                            )}
                          </div>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            <Button variant="outline" size="sm" onClick={() => openReviewModal(app)}>
                              <Eye className="h-4 w-4 mr-1" /> Review
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => handleConfirmSubmit(app.log_id)}
                              disabled={submitting === app.log_id}
                              loading={submitting === app.log_id}
                            >
                              <Send className="h-4 w-4 mr-1" /> Submit
                            </Button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Pagination */}
                  {totalPreparedPages > 1 && (
                    <div className="mt-6 flex items-center justify-between">
                      <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                        Showing {((preparedPage - 1) * preparedPageSize) + 1} to {Math.min(preparedPage * preparedPageSize, filteredPrepared.length)} of {filteredPrepared.length} applications
                      </p>
                      <div className="flex items-center gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setPreparedPage(p => Math.max(1, p - 1))}
                          disabled={preparedPage === 1}
                        >
                          <ChevronLeft className="h-4 w-4" />
                        </Button>
                        <span className="px-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
                          Page {preparedPage} of {totalPreparedPages}
                        </span>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setPreparedPage(p => Math.min(totalPreparedPages, p + 1))}
                          disabled={preparedPage === totalPreparedPages}
                        >
                          <ChevronRight className="h-4 w-4" />
                        </Button>
                        <Select
                          value={String(preparedPageSize)}
                          onValueChange={(value: string) => { setPreparedPageSize(Number(value)); setPreparedPage(1); }}
                          className="w-auto"
                        >
                          <option value="10">10 per page</option>
                          <option value="25">25 per page</option>
                          <option value="50">50 per page</option>
                        </Select>
                      </div>
                    </div>
                  )}
                </>
              )}
            </CardContent>
          </Card>
        )}

        {activeTab === 'stats' && (
          <div className="space-y-6">
            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Statistics</CardTitle>
                <CardDescription>Auto-apply pipeline performance metrics</CardDescription>
              </CardHeader>
              <CardContent>
                {statsLoading ? (
                  <div className="flex items-center justify-center h-64">
                    <Loader2 className="h-8 w-8 animate-spin" style={{ color: 'var(--accent-blue)' }} />
                  </div>
                ) : stats ? (
                  <>
                    <div className="stats-grid">
                      <div className="stat-card glass-blue">
                        <div className="stat-icon icon-bg-blue">
                          <Send className="h-5 w-5" />
                        </div>
                        <div className="stat-content">
                          <p className="stat-value">{stats.total_processed}</p>
                          <p className="stat-label">Total Processed</p>
                        </div>
                      </div>
                      <div className="stat-card glass-green">
                        <div className="stat-icon icon-bg-green">
                          <CheckCircle className="h-5 w-5" />
                        </div>
                        <div className="stat-content">
                          <p className="stat-value">{stats.successful_submissions}</p>
                          <p className="stat-label">Successful Submissions</p>
                        </div>
                      </div>
                      <div className="stat-card glass-purple">
                        <div className="stat-icon icon-bg-purple">
                          <Clock3 className="h-5 w-5" />
                        </div>
                        <div className="stat-content">
                          <p className="stat-value">{stats.daily_count}</p>
                          <p className="stat-label">Last 24 Hours</p>
                        </div>
                      </div>
                      <div className="stat-card glass-orange">
                        <div className="stat-icon icon-bg-orange">
                          <TrendingUp className="h-5 w-5" />
                        </div>
                        <div className="stat-content">
                          <p className="stat-value">{stats.success_rate.toFixed(1)}%</p>
                          <p className="stat-label">Success Rate</p>
                        </div>
                      </div>
                    </div>

                    <div className="content-grid mt-6">
                      <div className="glass-subtle p-4 rounded-xl" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <p className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>{stats.weekly_count}</p>
                        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Last 7 Days</p>
                      </div>
                      <div className="glass-subtle p-4 rounded-xl" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <p className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>{stats.monthly_count}</p>
                        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Last 30 Days</p>
                      </div>
                      <div className="glass-subtle p-4 rounded-xl" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <p className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>{Object.values(stats.by_status).reduce((a, b) => a + b, 0)}</p>
                        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Total Log Entries</p>
                      </div>
                    </div>

                    {Object.keys(stats.by_status).length > 0 && (
                      <div className="mt-6">
                        <h4 className="font-medium mb-3" style={{ color: 'var(--text-secondary)' }}>By Status</h4>
                        <div className="flex flex-wrap gap-2">
                          {Object.entries(stats.by_status).map(([status, count]) => (
                            <Badge key={status} variant="slate" className="text-xs">
                              {status.replace(/_/g, ' ')}: {count}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="empty-state">
                    <div className="empty-state-icon icon-bg-slate">
                      <AlertCircle className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                    </div>
                    <h3 className="empty-state-title">No statistics available</h3>
                    <p className="empty-state-description">Statistics will appear here after auto-apply processes some jobs.</p>
                    <Button variant="outline" onClick={fetchStats}>Load Statistics</Button>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {reviewModalOpen && selectedPrepared && (
          <div className="fixed inset-0 z-50 flex items-center justify-center" style={{
            background: 'rgba(38, 50, 71, 0.25)',
            backdropFilter: 'blur(8px)',
            WebkitBackdropFilter: 'blur(8px)',
            padding: 'var(--space-4)'
          }}>
            <Card variant="glass-strong" className="w-full max-w-4xl max-h-[90vh] overflow-y-auto animate-scale-in">
              <div className="flex items-center justify-between p-4 border-b" style={{ borderColor: 'var(--glass-border)' }}>
                <div>
                  <h3 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>{selectedPrepared.job_title}</h3>
                  <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>{selectedPrepared.company}</p>
                </div>
                <Button variant="ghost" size="sm" onClick={closeReviewModal}>
                  <X className="h-5 w-5" />
                </Button>
              </div>
              <div className="p-4 overflow-y-auto max-h-[70vh]">
                <div className="grid gap-6 lg:grid-cols-2">
                  {/* Left Column - Job & Application Info */}
                  <div className="space-y-6">
                    <Card variant="glass-panel">
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                          <FileText className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} />
                          Job Information
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Job Title</label>
                          <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{selectedPrepared.job_title}</p>
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Company</label>
                          <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{selectedPrepared.company || 'N/A'}</p>
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>ATS Provider</label>
                          <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{selectedPrepared.portal_provider || 'Unknown'}</p>
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Application URL</label>
                          {selectedPrepared.job_url ? (
                            <a href={selectedPrepared.job_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm underline flex items-center gap-1" style={{ color: 'var(--accent-blue)' }}>
                              {selectedPrepared.job_url}
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          ) : (
                            <p className="mt-1" style={{ color: 'var(--text-tertiary)' }}>Not available</p>
                          )}
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Prepared At</label>
                          <p className="mt-1 font-medium" style={{ color: 'var(--text-primary)' }}>{formatDate(selectedPrepared.created_at)}</p>
                        </div>
                      </CardContent>
                    </Card>

                    <Card variant="glass-panel">
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                          <AlertTriangle className="h-5 w-5" style={{ color: 'var(--accent-yellow)' }} />
                          Eligibility Analysis
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="flex items-center gap-3">
                          <div className={`w-3 h-3 rounded-full ${selectedPrepared.eligibility_passed === true ? 'bg-green-500' : selectedPrepared.eligibility_passed === false ? 'bg-red-500' : 'bg-gray-300'}`} />
                          <span className="font-medium" style={{ color: 'var(--text-primary)' }}>
                            {selectedPrepared.eligibility_passed === true ? 'Eligibility Passed' : selectedPrepared.eligibility_passed === false ? 'Eligibility Failed' : 'Not Checked'}
                          </span>
                        </div>
                        {selectedPrepared.job_score !== undefined && selectedPrepared.job_score !== null && (
                          <div>
                            <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Job Match Score</label>
                            <div className="mt-1 flex items-center gap-3">
                              <div className="flex-1 h-2 rounded-full overflow-hidden" style={{ background: 'var(--accent-slate-bg)' }}>
                                <div className="h-full rounded-full" style={{ background: 'var(--accent-blue)', width: `${Math.min(100, Math.max(0, selectedPrepared.job_score))}%` }} />
                              </div>
                              <span className="font-mono text-sm" style={{ color: 'var(--text-secondary)' }}>{selectedPrepared.job_score}%</span>
                            </div>
                            {selectedPrepared.min_score_threshold !== undefined && selectedPrepared.min_score_threshold !== null && (
                              <p className="mt-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>Minimum threshold: {selectedPrepared.min_score_threshold}%</p>
                            )}
                          </div>
                        )}
                        {selectedPrepared.eligibility_reasons && selectedPrepared.eligibility_reasons.length > 0 && (
                          <div>
                            <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Eligibility Reasons</label>
                            <ul className="mt-2 list-disc list-inside space-y-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                              {selectedPrepared.eligibility_reasons.map((reason: string, i: number) => (
                                <li key={i}>{reason}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {selectedPrepared.eligibility_details && Object.keys(selectedPrepared.eligibility_details).length > 0 && (
                          <details className="group">
                            <summary className="cursor-pointer text-sm underline flex items-center gap-1" style={{ color: 'var(--accent-blue)' }}>
                              <Info className="h-4 w-4" />
                              View detailed eligibility analysis
                            </summary>
                            <pre className="mt-2 text-xs p-3 rounded-lg overflow-x-auto font-mono" style={{
                              background: 'var(--accent-slate-bg)',
                              color: 'var(--accent-slate)',
                              border: '1px solid var(--accent-slate-border)'
                            }}>
                              {JSON.stringify(selectedPrepared.eligibility_details, null, 2)}
                            </pre>
                          </details>
                        )}
                      </CardContent>
                    </Card>

                    <Card variant="glass-panel">
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                          <FileText className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} />
                          Prepared Documents
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="flex items-center gap-3 p-3 rounded-lg glass-subtle" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                          <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${selectedPrepared.cv_document_id ? 'bg-green-100' : 'bg-red-100'}`}>
                            <FileText className={`h-5 w-5 ${selectedPrepared.cv_document_id ? 'text-green-600' : 'text-red-600'}`} />
                          </div>
                          <div className="flex-1">
                            <p className="font-medium" style={{ color: 'var(--text-primary)' }}>Tailored CV</p>
                            <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                              {selectedPrepared.cv_document_id ? `Document ID: ${selectedPrepared.cv_document_id}` : 'Not generated'}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3 p-3 rounded-lg glass-subtle" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                          <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${selectedPrepared.cover_letter_document_id ? 'bg-green-100' : 'bg-red-100'}`}>
                            <FileText className={`h-5 w-5 ${selectedPrepared.cover_letter_document_id ? 'text-green-600' : 'text-red-600'}`} />
                          </div>
                          <div className="flex-1">
                            <p className="font-medium" style={{ color: 'var(--text-primary)' }}>Cover Letter</p>
                            <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                              {selectedPrepared.cover_letter_document_id ? `Document ID: ${selectedPrepared.cover_letter_document_id}` : 'Not generated'}
                            </p>
                          </div>
                        </div>
                        {!selectedPrepared.cv_document_id || !selectedPrepared.cover_letter_document_id ? (
                          <div className="p-3 rounded-lg alert alert-yellow flex items-center gap-2">
                            <AlertTriangle className="h-4 w-4 flex-shrink-0" style={{ color: 'inherit' }} />
                            <span className="text-sm">Some documents are missing. The application may require manual document preparation.</span>
                          </div>
                        ) : (
                          <div className="p-3 rounded-lg alert alert-green flex items-center gap-2">
                            <CheckCircle className="h-4 w-4 flex-shrink-0" style={{ color: 'inherit' }} />
                            <span className="text-sm">All documents are prepared and ready for submission.</span>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  </div>

                  {/* Right Column - Submission Details & Actions */}
                  <div className="space-y-6">
                    <Card variant="glass-panel">
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                          <Send className="h-5 w-5" style={{ color: 'var(--accent-blue)' }} />
                          Submission Details
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Current Status</label>
                          <p className="mt-1">
                            <Badge variant={statusVariants[selectedPrepared.status as AutoApplyStatus] || 'badge-slate' as any}>
                              {statusLabels[selectedPrepared.status as AutoApplyStatus] || selectedPrepared.status}
                            </Badge>
                          </p>
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Portal Application ID</label>
                          <p className="mt-1 font-mono text-sm" style={{ color: 'var(--text-primary)' }}>{selectedPrepared.portal_application_id || 'Not yet submitted'}</p>
                        </div>
                        <div>
                          <label className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>Portal URL</label>
                          {selectedPrepared.portal_url ? (
                            <a href={selectedPrepared.portal_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm underline flex items-center gap-1" style={{ color: 'var(--accent-blue)' }}>
                              {selectedPrepared.portal_url}
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          ) : (
                            <p className="mt-1" style={{ color: 'var(--text-tertiary)' }}>Will be provided after submission</p>
                          )}
                        </div>
                        {selectedPrepared.submission_response && Object.keys(selectedPrepared.submission_response).length > 0 && (
                          <details className="group">
                            <summary className="cursor-pointer text-sm underline flex items-center gap-1" style={{ color: 'var(--accent-blue)' }}>
                              <Info className="h-4 w-4" />
                              View submission response
                            </summary>
                            <pre className="mt-2 text-xs p-3 rounded-lg overflow-x-auto font-mono" style={{
                              background: 'var(--accent-slate-bg)',
                              color: 'var(--accent-slate)',
                              border: '1px solid var(--accent-slate-border)'
                            }}>
                              {JSON.stringify(selectedPrepared.submission_response, null, 2)}
                            </pre>
                          </details>
                        )}
                      </CardContent>
                    </Card>

                    <Card variant="glass-panel" className="border-amber-200" style={{ background: 'var(--accent-yellow-bg)', borderColor: 'var(--accent-yellow-border)' }}>
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-[var(--accent-yellow)]">
                          <AlertTriangle className="h-5 w-5" />
                          Manual-Assisted Workflow
                        </CardTitle>
                        <CardDescription>This ATS provider does not support automated submission. You will need to complete the application manually.</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="space-y-3 text-sm">
                          <div className="flex items-start gap-3 p-3 glass-subtle rounded-lg" style={{ borderColor: 'var(--accent-yellow-border)' }}>
                            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center text-xs font-bold">1</span>
                            <div>
                              <p className="font-medium" style={{ color: 'var(--accent-yellow)' }}>Open the Application Portal</p>
                              <p style={{ color: 'var(--accent-yellow)' }}>Click the link below to open the ATS application page in a new tab.</p>
                            </div>
                          </div>
                          <div className="flex items-start gap-3 p-3 glass-subtle rounded-lg" style={{ borderColor: 'var(--accent-yellow-border)' }}>
                            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center text-xs font-bold">2</span>
                            <div>
                              <p className="font-medium" style={{ color: 'var(--accent-yellow)' }}>Fill in the Application Form</p>
                              <p style={{ color: 'var(--accent-yellow)' }}>Use the prepared CV and cover letter. Copy prepared answers for common questions.</p>
                            </div>
                          </div>
                          <div className="flex items-start gap-3 p-3 glass-subtle rounded-lg" style={{ borderColor: 'var(--accent-yellow-border)' }}>
                            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center text-xs font-bold">3</span>
                            <div>
                              <p className="font-medium" style={{ color: 'var(--accent-yellow)' }}>Submit the Application</p>
                              <p style={{ color: 'var(--accent-yellow)' }}>Complete the submission on the ATS portal. Note the application ID if provided.</p>
                            </div>
                          </div>
                          <div className="flex items-start gap-3 p-3 glass-subtle rounded-lg" style={{ borderColor: 'var(--accent-yellow-border)' }}>
                            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center text-xs font-bold">4</span>
                            <div>
                              <p className="font-medium" style={{ color: 'var(--accent-yellow)' }}>Update Status Here</p>
                              <p style={{ color: 'var(--accent-yellow)' }}>Return to this page and mark the application as submitted with the portal application ID.</p>
                            </div>
                          </div>
                        </div>
                        {selectedPrepared.job_url && (
                          <a
                            href={selectedPrepared.job_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg transition-colors"
                            style={{ background: 'var(--accent-yellow)', color: 'var(--accent-yellow)' }}
                          >
                            <ExternalLink className="h-4 w-4" />
                            Open Application Portal
                          </a>
                        )}
                        <div className="pt-4 border-t" style={{ borderColor: 'var(--accent-yellow-border)' }}>
                          <label className="block text-sm font-medium mb-2" style={{ color: 'var(--accent-yellow)' }}>Mark as Submitted (after completing on portal)</label>
                          <div className="flex gap-2">
                            <Input placeholder="Portal Application ID" className="flex-1" />
                            <Button variant="secondary" size="sm">Mark Submitted</Button>
                          </div>
                          <p className="text-xs mt-1" style={{ color: 'var(--accent-yellow)' }}>This will update the application status and record the action in history.</p>
                        </div>
                      </CardContent>
                    </Card>

                    {/* Confirm Submission Section */}
                    <Card variant="glass-panel" className="border-green-200" style={{ background: 'var(--accent-green-bg)', borderColor: 'var(--accent-green-border)' }}>
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-[var(--accent-green)]">
                          <CheckCircle className="h-5 w-5" />
                          Confirm & Submit
                        </CardTitle>
                        <CardDescription>Review the details above and confirm to submit this application via the ATS provider.</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="flex items-center gap-3 p-3 glass-subtle rounded-lg" style={{ borderColor: 'var(--accent-green-border)' }}>
                          <div className="w-10 h-10 rounded-lg bg-green-100 flex items-center justify-center">
                            <Send className="h-5 w-5 text-green-600" />
                          </div>
                          <div>
                            <p className="font-medium" style={{ color: 'var(--accent-green)' }}>Ready to submit</p>
                            <p className="text-sm" style={{ color: 'var(--accent-green)' }}>All documents are prepared. Click below to confirm submission.</p>
                          </div>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            variant="secondary"
                            size="lg"
                            className="flex-1"
                            onClick={() => handleConfirmSubmit(selectedPrepared.log_id)}
                            disabled={submitting === selectedPrepared.log_id}
                            loading={submitting === selectedPrepared.log_id}
                          >
                            <Send className="h-4 w-4 mr-2" />
                            Confirm & Submit Application
                          </Button>
                          <Button variant="outline" size="lg" onClick={closeReviewModal}>
                            Cancel
                          </Button>
                        </div>
                        <p className="text-xs" style={{ color: 'var(--accent-green)' }}>
                          This will submit the application via the ATS provider and update the status to "Submitted".
                        </p>
                      </CardContent>
                    </Card>
                  </div>
                </div>
              </div>
            </Card>
          </div>
        )}
      </div>
    </div>
  )
}
