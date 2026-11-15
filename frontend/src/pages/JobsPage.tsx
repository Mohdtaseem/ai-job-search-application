import { useEffect, useState, useMemo, useRef } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, pollTaskStatus, autoApplyApi, jobSourcesApi } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { ApplicationLinks } from '../components/jobs/ApplicationLinks'
import { Select } from '../components/ui/Select'
import { clsx } from 'clsx'
import { Plus, Search, Brain, Trash2, Star, Loader2, Send, FileText, Filter, X, Sparkles, Upload } from 'lucide-react'
import { toast } from 'react-hot-toast'
import type { SavedJob } from '../types'

const scrapeSchema = z.object({
  url: z.string().url('Invalid URL'),
})

type ScrapeForm = z.infer<typeof scrapeSchema>

export function JobsPage() {
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([])
  const [loading, setLoading] = useState(true)
  const [scraping, setScraping] = useState(false)
  const [rankingAll, setRankingAll] = useState(false)
  const [rankingJobId, setRankingJobId] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'saved' | 'scrape'>('saved')
  const [selectedJobs, setSelectedJobs] = useState<Set<string>>(new Set())
  const [preparingBulk, setPreparingBulk] = useState(false)
  const [discovering, setDiscovering] = useState(false)
  const [importingLinkedIn, setImportingLinkedIn] = useState(false)
  const linkedinCsvInput = useRef<HTMLInputElement>(null)
  const [autoApplyEnabled, setAutoApplyEnabled] = useState(false)

  // Filter state
  const [minMatchScore, setMinMatchScore] = useState<number | ''>('')
  const [locationFilter, setLocationFilter] = useState<string>('')
  const [jobTypeFilter, setJobTypeFilter] = useState<string>('')
  const [showFilters, setShowFilters] = useState(false)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ScrapeForm>({
    resolver: zodResolver(scrapeSchema),
  })

  // Filter logic (must be before selection handlers that use them)
  const hasActiveFilters = minMatchScore !== '' || locationFilter || jobTypeFilter

  const filteredJobs = useMemo(() => {
    return savedJobs.filter(job => {
      // Match score filter
      if (minMatchScore !== '' && job.overall_score !== null && job.overall_score < Number(minMatchScore)) {
        return false
      }
      // Location filter (case-insensitive partial match)
      if (locationFilter && job.job?.location) {
        if (!job.job.location.toLowerCase().includes(locationFilter.toLowerCase())) {
          return false
        }
      }
      // Job type filter
      if (jobTypeFilter && job.job?.job_type) {
        if (!job.job.job_type.toLowerCase().includes(jobTypeFilter.toLowerCase())) {
          return false
        }
      }
      return true
    })
  }, [savedJobs, minMatchScore, locationFilter, jobTypeFilter])

  // Get unique locations and job types for filter dropdowns
  const uniqueLocations = useMemo(() => {
    const locations = savedJobs
      .map(j => j.job?.location)
      .filter((loc): loc is string => !!loc)
    return [...new Set(locations)].sort()
  }, [savedJobs])

  const uniqueJobTypes = useMemo(() => {
    const types = savedJobs
      .map(j => j.job?.job_type)
      .filter((t): t is string => !!t)
    return [...new Set(types)].sort()
  }, [savedJobs])

  // Bulk selection handlers
  const toggleSelectAll = () => {
    const jobsToConsider = hasActiveFilters ? filteredJobs : savedJobs
    if (selectedJobs.size === jobsToConsider.length) {
      setSelectedJobs(new Set())
    } else {
      setSelectedJobs(new Set(jobsToConsider.map(j => j.id)))
    }
  }

  const toggleJobSelection = (jobId: string) => {
    setSelectedJobs(prev => {
      const next = new Set(prev)
      if (next.has(jobId)) {
        next.delete(jobId)
      } else {
        next.add(jobId)
      }
      return next
    })
  }

  const isJobSelected = (jobId: string) => selectedJobs.has(jobId)

  const isAllSelected = hasActiveFilters
    ? filteredJobs.length > 0 && selectedJobs.size === filteredJobs.length
    : selectedJobs.size > 0 && selectedJobs.size === savedJobs.length

  // Clear selection when filters change
  useEffect(() => {
    setSelectedJobs(new Set())
  }, [minMatchScore, locationFilter, jobTypeFilter])

  useEffect(() => {
    fetchSavedJobs()
    autoApplyApi.getSettings()
      .then((response) => setAutoApplyEnabled(response.data.auto_apply_enabled))
      .catch(() => setAutoApplyEnabled(false))
  }, [])

  const fetchSavedJobs = async () => {
    setLoading(true)
    try {
      const res = await api.get('/jobs/saved?limit=50')
      setSavedJobs(res.data)
    } catch (error) {
      toast.error('Failed to load saved jobs')
    } finally {
      setLoading(false)
    }
  }

  const handleLinkedInCsvImport = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)
    setImportingLinkedIn(true)
    try {
      const response = await api.post('/jobs/import/linkedin-saved', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const { imported, skipped, linkedin_share_percent } = response.data
      toast.success(`${imported} LinkedIn jobs imported; ${skipped} skipped. LinkedIn share: ${linkedin_share_percent}%.`)
      await fetchSavedJobs()
      setActiveTab('saved')
    } catch (error: any) {
      toast.error(error?.response?.data?.detail || 'Could not import this LinkedIn CSV')
    } finally {
      setImportingLinkedIn(false)
    }
  }

  const handleTaskCompletion = async (jobId: string, onSuccess: () => void, onError?: (msg: string) => void) => {
    try {
      const result = await pollTaskStatus(
        jobId,
        (status) => {
          if (status === 'started') {
            toast.loading('Processing...', { id: jobId })
          }
        }
      )
      toast.dismiss(jobId)
      if (result.status === 'finished') {
        onSuccess()
      } else if (onError) {
        onError(result.error || 'Task failed')
      }
    } catch (error: unknown) {
      toast.dismiss(jobId)
      const message = error instanceof Error ? error.message : 'Task failed'
      if (onError) onError(message)
    }
  }

  const onScrapeSubmit = async (data: ScrapeForm) => {
    setScraping(true)
    try {
      const response = await api.post('/jobs/scrape', { url: data.url })
      if (response.data.status === 'queued') {
        toast.loading('Scraping job...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Job scraped successfully', { id: response.data.job_id })
            reset()
            fetchSavedJobs()
          },
          (msg) => toast.error(msg, { id: response.data.job_id })
        )
      }
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to scrape job'
      toast.error(message)
    } finally {
      setScraping(false)
    }
  }

  const handleRankJob = async (savedJobId: string) => {
    try {
      const response = await api.post(`/jobs/saved/${savedJobId}/rank`)
      if (response.data.status === 'queued') {
        setRankingJobId(savedJobId)
        toast.loading('Ranking job...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success('Job ranked', { id: response.data.job_id })
            fetchSavedJobs()
            setRankingJobId(null)
          },
          (msg) => {
            toast.error(msg, { id: response.data.job_id })
            setRankingJobId(null)
          }
        )
      }
    } catch {
      toast.error('Failed to rank job')
      setRankingJobId(null)
    }
  }

  const handleRankAll = async () => {
    setRankingAll(true)
    try {
      const response = await api.post('/jobs/saved/rank-all')
      if (response.data.status === 'queued') {
        toast.loading('Ranking all jobs...', { id: response.data.job_id })
        await handleTaskCompletion(
          response.data.job_id,
          () => {
            toast.success(`Ranking completed`, { id: response.data.job_id })
            fetchSavedJobs()
          },
          (msg) => toast.error(msg, { id: response.data.job_id })
        )
      }
    } catch {
      toast.error('Failed to rank jobs')
    } finally {
      setRankingAll(false)
    }
  }

  const handleBulkApply = async () => {
    if (selectedJobs.size === 0) return
    setPreparingBulk(true)
    try {
      const jobIds = Array.from(selectedJobs)
        .map((savedJobId) => savedJobs.find((job) => job.id === savedJobId)?.job_id)
        .filter((jobId): jobId is string => Boolean(jobId))
      if (autoApplyEnabled) {
        const response = await autoApplyApi.processJobs(jobIds)
        const { selected, ranking_queued: rankingQueued, auto_apply_queued: applyQueued } = response.data
        if (rankingQueued > 0) {
          toast.success(
            `${selected} job(s) accepted: ${rankingQueued} need profile ranking first; ${applyQueued} are queued for auto-apply. Track progress in Auto-Apply → Logs.`,
            { duration: 7000 }
          )
        } else {
          toast.success(`${applyQueued} job(s) queued. Track progress in Auto-Apply → Logs.`, { duration: 6000 })
        }
      } else {
        const results = await Promise.allSettled(
          jobIds.map((jobId) => api.post('/jobs/applications', { job_id: jobId }))
        )
        const created = results.filter((result) => result.status === 'fulfilled').length
        if (!created) {
          toast.error('Could not create application drafts')
          return
        }
        toast.success(`Created ${created} application draft(s)`)
      }
      setSelectedJobs(new Set())
      fetchSavedJobs()
    } catch (error: any) {
      toast.error(error?.response?.data?.detail || 'Could not process the selected jobs')
    } finally {
      setPreparingBulk(false)
    }
  }

  const handleDiscoverJobs = async () => {
    setDiscovering(true)
    try {
      const response = await jobSourcesApi.discoverForProfile()
      const result = await pollTaskStatus(response.data.job_id)
      const discovery = result.result || {}
      const status = discovery.status
      const errorTypes: string[] = Array.isArray(discovery.errors)
        ? discovery.errors.map((error: any) => typeof error === 'string' ? error : error?.type).filter(Boolean)
        : []
      await fetchSavedJobs()
      const found = discovery.jobs_discovered ?? 0
      const saved = discovery.jobs_saved ?? 0
      const ranked = discovery.ranked_count ?? 0

      if (status === 'no_results') {
        toast.error('No matching jobs found. Try a different job title or location.')
      } else if (status === 'no_eligible_jobs') {
        toast.error('Jobs were found, but none had valid LinkedIn or Indeed application links.')
      } else if (status === 'error') {
        toast.error(errorTypes.includes('timeout')
          ? 'Job search timed out. Please try again.'
          : 'Job search is temporarily unavailable. Please try again later.')
      } else if (status === 'partial') {
        if (found > 0) {
          toast.success(`Found ${found} new jobs; ${saved} matched your profile and ${ranked} ranked. Some searches were unavailable, so results may be incomplete.`)
        } else {
          toast.error(errorTypes.includes('timeout')
            ? 'Job search timed out. Please try again.'
            : 'Job search is temporarily unavailable. Please try again later.')
        }
      } else if (found > 0) {
        toast.success(`Found ${found} new jobs; ${saved} matched your profile and ${ranked} ranked`)
      } else {
        // Treat legacy or malformed zero-result task responses as no matches,
        // never as a successful search.
        toast.error('No matching jobs found. Try a different job title or location.')
      }
    } catch {
      toast.error('Job search is temporarily unavailable. Please try again later.')
    } finally {
      setDiscovering(false)
    }
  }

  const handleBulkGenerateDocs = async () => {
    if (selectedJobs.size === 0) return
    setPreparingBulk(true)
    try {
      const jobIds = Array.from(selectedJobs)
      // Collect all valid job_ids in one request
      const targetJobIds: string[] = []
      for (const savedJobId of jobIds) {
        const savedJob = savedJobs.find(j => j.id === savedJobId)
        if (savedJob && savedJob.job_id) {
          targetJobIds.push(savedJob.job_id)
        }
      }
      if (targetJobIds.length === 0) {
        toast.error('No valid jobs selected')
        return
      }
      // Single bulk request with all job_ids
      await api.post('/documents/application/bulk', { job_ids: targetJobIds })
      toast.success(`Document generation queued for ${targetJobIds.length} job(s)`)
      setSelectedJobs(new Set())
    } catch {
      toast.error('Failed to queue document generation')
    } finally {
      setPreparingBulk(false)
    }
  }

  const handleUnsaveJob = async (savedJobId: string) => {
    if (!confirm('Remove this saved job?')) return
    try {
      await api.delete(`/jobs/saved/${savedJobId}`)
      toast.success('Job removed')
      setSavedJobs(savedJobs.filter(j => j.id !== savedJobId))
    } catch {
      toast.error('Failed to remove job')
    }
  }

  const handleApply = async (savedJob: SavedJob) => {
    try {
      await api.post('/jobs/applications', { job_id: savedJob.job_id })
      toast.success('Application created')
    } catch {
      toast.error('Failed to create application')
    }
  }

  const clearFilters = () => {
    setMinMatchScore('')
    setLocationFilter('')
    setJobTypeFilter('')
  }

  const getScoreColor = (score: number | null) => {
    if (score === null) return 'text-slate-400'
    if (score >= 80) return 'text-green-600'
    if (score >= 60) return 'text-yellow-600'
    return 'text-red-600'
  }

  const getVerdictBadge = (verdict: string | null) => {
    const variants: Record<string, 'green' | 'blue' | 'yellow' | 'red' | 'slate'> = {
      strong_match: 'green',
      good_match: 'blue',
      weak_match: 'yellow',
      mismatch: 'red',
    }
    return variants[verdict || ''] || 'slate'
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="page-title">Jobs</h1>
            <p className="page-description">Find recent roles matched to your profile and manage applications</p>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>
              Discover Jobs searches Google Jobs for profile-matched roles with LinkedIn and Indeed application links.
            </p>
            <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
              Search results link to the job board. Applications on LinkedIn and Indeed must be submitted there unless an approved integration is configured.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input ref={linkedinCsvInput} type="file" accept=".csv,text/csv" className="hidden" onChange={handleLinkedInCsvImport} />
            <Button variant="outline" size="lg" onClick={() => linkedinCsvInput.current?.click()} loading={importingLinkedIn} disabled={importingLinkedIn}>
              <Upload className="h-4 w-4 mr-2" /> Import LinkedIn Saved Jobs
            </Button>
            <Button variant="primary" size="lg" onClick={handleDiscoverJobs} loading={discovering} disabled={discovering}>
              <Sparkles className="h-4 w-4 mr-2" /> Discover Jobs
            </Button>
          </div>
        </div>

        {/* Tabs */}
        <div className="tabs-list" style={{ borderColor: 'var(--glass-border-subtle)', background: 'var(--glass-subtle)' }}>
          <button
            onClick={() => setActiveTab('saved')}
            className={`tab-trigger ${activeTab === 'saved' ? 'active' : ''}`}
          >
            Saved Jobs ({hasActiveFilters ? filteredJobs.length : savedJobs.length})
          </button>
          <button
            onClick={() => setActiveTab('scrape')}
            className={`tab-trigger ${activeTab === 'scrape' ? 'active' : ''}`}
          >
            Add Job
          </button>
        </div>

        {activeTab === 'saved' && (
          <>
            {/* Bulk actions bar */}
            {selectedJobs.size > 0 && (
              <Card variant="glass-blue" className="animate-slide-down">
                <CardContent className="p-4">
                  <div className="flex items-center justify-between flex-wrap gap-4">
                    <div className="flex items-center gap-4">
                      <span className="font-medium" style={{ color: 'var(--accent-blue)' }}>
                        {selectedJobs.size} job{selectedJobs.size !== 1 ? 's' : ''} selected
                      </span>
                      <Button variant="outline" size="sm" onClick={() => setSelectedJobs(new Set())}>
                        Deselect All
                      </Button>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" onClick={handleBulkGenerateDocs} disabled={preparingBulk} loading={preparingBulk}>
                        <FileText className="h-4 w-4 mr-1" /> Generate Docs
                      </Button>
                      <Button variant="primary" size="sm" onClick={handleBulkApply} disabled={preparingBulk} loading={preparingBulk}>
                        <Send className="h-4 w-4 mr-1" /> {autoApplyEnabled ? 'Queue Auto-Apply' : 'Create Application Drafts'}
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div>
                    <CardTitle>Saved Jobs</CardTitle>
                    <CardDescription>Jobs you're tracking with AI match scores</CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Button variant="outline" size="sm" onClick={() => setShowFilters(!showFilters)}>
                      <Filter className="h-4 w-4 mr-1" /> Filters
                    </Button>
                    {savedJobs.length > 0 && (
                      <div className="flex items-center gap-2">
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={isAllSelected}
                            onChange={toggleSelectAll}
                            className="w-4 h-4 rounded" style={{
                              accentColor: 'var(--accent-blue)',
                              borderColor: 'var(--glass-border)'
                            }}
                            aria-label="Select all jobs"
                          />
                          <span className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Select All</span>
                        </label>
                      </div>
                    )}
                    <Button variant="outline" size="sm" onClick={handleRankAll} loading={rankingAll}>
                      <Brain className="h-4 w-4 mr-1" /> Rank All
                    </Button>
                  </div>
                </div>

                {/* Filter Panel */}
                {showFilters && (
                  <div className="mt-4 p-4 glass-subtle rounded-xl animate-slide-down" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                    <div className="flex flex-wrap items-end gap-4">
                      <div className="flex-1 min-w-[150px]">
                        <label className="label-base">Min Match Score</label>
                        <Select
                          value={minMatchScore}
                          onValueChange={(value) => setMinMatchScore(value === '' ? '' : Number(value))}
                        >
                          <option value="">Any score</option>
                          <option value="50">50%+</option>
                          <option value="60">60%+</option>
                          <option value="70">70%+</option>
                          <option value="80">80%+</option>
                          <option value="90">90%+</option>
                        </Select>
                      </div>
                      <div className="flex-1 min-w-[150px]">
                        <label className="label-base">Location</label>
                        <Select value={locationFilter} onValueChange={setLocationFilter}>
                          <option value="">Any location</option>
                          {uniqueLocations.map(loc => (
                            <option key={loc} value={loc}>{loc}</option>
                          ))}
                        </Select>
                      </div>
                      <div className="flex-1 min-w-[150px]">
                        <label className="label-base">Job Type</label>
                        <Select value={jobTypeFilter} onValueChange={setJobTypeFilter}>
                          <option value="">Any type</option>
                          {uniqueJobTypes.map(type => (
                            <option key={type} value={type}>{type}</option>
                          ))}
                        </Select>
                      </div>
                      {hasActiveFilters && (
                        <Button variant="ghost" size="sm" onClick={clearFilters} className="h-10">
                          <X className="h-4 w-4 mr-1" /> Clear
                        </Button>
                      )}
                    </div>
                    {hasActiveFilters && (
                      <p className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                        Showing {filteredJobs.length} of {savedJobs.length} jobs
                      </p>
                    )}
                  </div>
                )}
              </CardHeader>
              <CardContent>
                {loading ? (
                  <div className="flex items-center justify-center h-64">
                    <div className="loading-spinner" />
                  </div>
                ) : filteredJobs.length === 0 ? (
                  <div className="empty-state">
                    <div className="empty-state-icon icon-bg-slate">
                      <Star className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
                    </div>
                    <h3 className="empty-state-title">
                      {hasActiveFilters ? 'No matching jobs' : 'No saved jobs yet'}
                    </h3>
                    <p className="empty-state-description">
                      {hasActiveFilters
                        ? 'Try adjusting your filters'
                        : 'Discover recent jobs that match your profile, or add a job from a URL'}
                    </p>
                    {hasActiveFilters ? (
                      <Button variant="outline" onClick={clearFilters}>
                        <X className="h-4 w-4 mr-1" /> Clear Filters
                      </Button>
                    ) : (
                      <Button variant="primary" onClick={() => setActiveTab('scrape')}>
                        <Plus className="h-4 w-4 mr-1" /> Add Job
                      </Button>
                    )}
                  </div>
                ) : (
                  <div className="space-y-3">
                    {filteredJobs.map((job) => (
                      <div key={job.id} className="glass-panel p-4 transition-all hover:glass-hover" style={{ borderColor: 'var(--glass-border)' }}>
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex items-center gap-3">
                            <label className="flex items-center cursor-pointer">
                              <input
                                type="checkbox"
                                checked={isJobSelected(job.id)}
                                onChange={() => toggleJobSelection(job.id)}
                                className="w-4 h-4 rounded" style={{
                                  accentColor: 'var(--accent-blue)',
                                  borderColor: 'var(--glass-border)'
                                }}
                                aria-label={`Select ${job.job?.title || 'job'}`}
                              />
                            </label>
                            <div className="flex-1 min-w-0">
                              <div className="flex items-start justify-between gap-4">
                                <div>
                                  <a href={`/jobs/${job.job_id}`} className="font-semibold hover:underline" style={{ color: 'var(--text-primary)' }}>
                                    {job.job?.title || 'Unknown'}
                                  </a>
                                  <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                                    {job.job?.company || 'Unknown'} • {job.job?.location || 'Remote'}
                                  </p>
                                  <div className="flex items-center gap-2 mt-2">
                                    {job.job?.portal && (
                                      <Badge variant="slate" className="text-xs">
                                        {job.job.portal}
                                      </Badge>
                                    )}
                                    {job.overall_score !== null && (
                                      <Badge variant="slate" className={clsx('text-xs font-medium', getScoreColor(job.overall_score))}>
                                        Match: {job.overall_score}%
                                      </Badge>
                                    )}
                                    {job.verdict && (
                                      <Badge variant={getVerdictBadge(job.verdict) as any} className="text-xs">
                                        {job.verdict.replace('_', ' ')}
                                      </Badge>
                                    )}
                                  </div>
                                </div>
                                <div className="flex items-center gap-2 flex-shrink-0">
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handleRankJob(job.id)}
                                    loading={rankingJobId === job.id}
                                  >
                                    {rankingJobId === job.id ? (
                                      <Loader2 className="h-4 w-4 animate-spin mr-1" />
                                    ) : (
                                      <Brain className="h-4 w-4 mr-1" />
                                    )}
                                    {rankingJobId === job.id ? 'Ranking...' : 'Rank'}
                                  </Button>
                                  <Button variant="outline" size="sm" onClick={() => handleApply(job)}>
                                    Apply
                                  </Button>
                                  <Button variant="ghost" size="sm" onClick={() => handleUnsaveJob(job.id)}>
                                    <Trash2 className="h-4 w-4" />
                                  </Button>
                                </div>
                              </div>
                              {job.job && <ApplicationLinks rawData={job.job.raw_data} compact />}
                              {job.notes && (
                                <p className="mt-3 text-sm break-words p-3 rounded-lg" style={{
                                  color: 'var(--text-secondary)',
                                  background: 'var(--glass-white)'
                                }}>{job.notes}</p>
                              )}
                              {job.tags.length > 0 && (
                                <div className="mt-3 flex flex-wrap gap-1">
                                  {job.tags.map((tag: string) => (
                                    <Badge variant="blue" key={tag} className="text-xs">
                                      {tag}
                                    </Badge>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        )}

        {activeTab === 'scrape' && (
          <Card variant="glass-panel">
            <CardHeader>
              <CardTitle>Add Job from URL</CardTitle>
              <CardDescription>Paste a job posting URL to scrape and save it for AI analysis</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit(onScrapeSubmit)} className="space-y-4 max-w-2xl">
                <Input
                  label="Job URL"
                  placeholder="https://example.com/jobs/123"
                  error={errors.url?.message}
                  {...register('url')}
                />
                <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                  Supported: LinkedIn, Indeed, company career pages, and most job boards
                </div>
              </form>
            </CardContent>
            <CardFooter className="flex justify-end">
              <Button type="submit" form="scrape-form" loading={scraping} size="lg" variant="primary">
                <Search className="h-4 w-4 mr-1" /> Scrape & Save
              </Button>
            </CardFooter>
          </Card>
        )}
      </div>
    </div>
  )
}
