import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Award, Brain, Briefcase, Check, Clock3, ExternalLink, FileText, MapPin, Send, Sparkles, Zap } from 'lucide-react'
import { toast } from 'react-hot-toast'
import { api, pollTaskStatus, autoApplyApi } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import type { Job, SavedJob } from '../types'

type RankBreakdown = Pick<SavedJob, 'overall_score' | 'verdict' | 'technical_score' | 'experience_score' | 'behavioral_score' | 'career_score' | 'strengths' | 'gaps'>

const emptyBreakdown: RankBreakdown = {
  overall_score: null,
  verdict: null,
  technical_score: null,
  experience_score: null,
  behavioral_score: null,
  career_score: null,
  strengths: [],
  gaps: [],
}

export function JobDetailPage() {
  const { jobId } = useParams<{ jobId: string }>()
  const navigate = useNavigate()
  const [job, setJob] = useState<Job | null>(null)
  const [savedJob, setSavedJob] = useState<SavedJob | null>(null)
  const [breakdown, setBreakdown] = useState<RankBreakdown>(emptyBreakdown)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [ranking, setRanking] = useState(false)
  const [action, setAction] = useState<'cv' | 'cover' | 'apply' | 'auto_apply' | null>(null)

  const loadJob = useCallback(async () => {
    if (!jobId) {
      setError('Job ID is missing from the URL.')
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      const [jobResponse, savedResponse] = await Promise.all([
        api.get<Job>(`/jobs/${jobId}`),
        api.get<SavedJob[]>('/jobs/saved', { params: { limit: 100 } }),
      ])
      const currentJob = jobResponse.data
      setJob(currentJob)
      const currentSaved = savedResponse.data.find((entry) => entry.job_id === currentJob.id)
      setSavedJob(currentSaved || null)
      setBreakdown(currentSaved || emptyBreakdown)
    } catch (cause: any) {
      setError(cause?.response?.status === 404
        ? 'This job could not be found or is no longer available.'
        : 'Could not load this job. Please try again.')
    } finally {
      setLoading(false)
    }
  }, [jobId])

  useEffect(() => { void loadJob() }, [loadJob])

  const saveJob = async () => {
    if (!job) return
    setSaving(true)
    try {
      const response = await api.post<SavedJob>('/jobs/saved', { job_id: job.id })
      setSavedJob(response.data)
      setBreakdown(response.data)
      toast.success('Job saved')
    } catch (cause: any) {
      if (cause?.response?.status === 400) {
        await loadJob()
        toast('This job is already saved')
      } else {
        toast.error('Could not save this job')
      }
    } finally {
      setSaving(false)
    }
  }

  const rankJob = async () => {
    if (!savedJob) {
      toast.error('Save this job before ranking it')
      return
    }
    setRanking(true)
    try {
      const response = await api.post(`/jobs/saved/${savedJob.id}/rank`)
      const taskId = response.data.job_id
      if (!taskId) throw new Error('Ranking task was not queued')
      toast.loading('Ranking job against your profile…', { id: taskId })
      const result = await pollTaskStatus(taskId)
      toast.dismiss(taskId)
      if (result.status === 'finished') {
        await loadJob()
        toast.success('Job ranking completed')
      } else {
        toast.error(result.error || 'Job ranking failed')
      }
    } catch (cause: any) {
      toast.error(cause?.response?.data?.detail || cause?.message || 'Could not rank this job')
    } finally {
      setRanking(false)
    }
  }

  const generateDocument = async (type: 'cv' | 'cover') => {
    if (!job) return
    setAction(type)
    try {
      const endpoint = type === 'cv' ? `/documents/cv/${job.id}` : `/documents/cover-letter/${job.id}`
      const response = await api.post(endpoint)
      if (response.data.status === 'queued' && response.data.job_id) {
        const taskId = response.data.job_id as string
        toast.loading(type === 'cv' ? 'Generating tailored CV…' : 'Generating cover letter…', { id: taskId })
        const result = await pollTaskStatus(taskId)
        toast.dismiss(taskId)
        if (result.status === 'finished') {
          toast.success('Document generated. View it in Documents.')
          navigate('/documents')
        } else {
          toast.error(result.error || 'Document generation failed')
        }
      } else {
        toast.success('Document generation queued')
      }
    } catch (cause: any) {
      toast.error(cause?.response?.data?.detail || 'Could not generate document')
    } finally {
      setAction(null)
    }
  }

  const applyToJob = async () => {
    if (!job) return
    setAction('apply')
    try {
      const response = await api.post('/jobs/applications', { job_id: job.id })
      toast.success('Application created')
      navigate(`/applications/${response.data.id}`)
    } catch (cause: any) {
      toast.error(cause?.response?.data?.detail || 'Could not create application')
    } finally {
      setAction(null)
    }
  }

  const triggerAutoApply = async () => {
    if (!job || !savedJob) {
      toast.error('Please save and rank the job first')
      return
    }
    setAction('auto_apply')
    try {
      // Trigger auto-apply for this specific job
      const response = await autoApplyApi.getSettings()
      const settings = response.data

      if (!settings.auto_apply_enabled) {
        toast.error('Auto-apply is disabled in settings')
        setAction(null)
        return
      }

      // Check if job meets minimum score
      if (savedJob.overall_score !== null && savedJob.overall_score < settings.min_overall_score) {
        toast.error(`Job score (${savedJob.overall_score}%) is below minimum threshold (${settings.min_overall_score}%)`)
        setAction(null)
        return
      }

      // Call the process-job endpoint
      toast.loading('Queuing auto-apply...', { id: 'auto-apply' })
      const result = await autoApplyApi.processJob(job.id)
      toast.dismiss('auto-apply')

      if (result.data.status === 'queued') {
        toast.success('Auto-apply queued! Check the Auto-Apply page for progress.')
      } else {
        toast.error(result.data.message || 'Failed to queue auto-apply')
      }
    } catch (cause: any) {
      toast.dismiss('auto-apply')
      toast.error(cause?.response?.data?.detail || 'Could not trigger auto-apply')
    } finally {
      setAction(null)
    }
  }

  if (loading) return <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}><div className="flex min-h-64 items-center justify-center" role="status" aria-label="Loading job"><div className="h-10 w-10 animate-spin rounded-full border-4 border-primary-500 border-t-transparent" /></div></div>

  if (error || !job) {
    return <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto'}}><div className="mx-auto max-w-3xl space-y-5"><Link to="/jobs" className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--accent-blue)' }}><ArrowLeft className="h-4 w-4" /> Back to jobs</Link><Card variant="glass-panel"><CardContent className="py-12 text-center"><Briefcase className="mx-auto mb-4 h-12 w-12" style={{ color: 'var(--accent-slate)' }} /><h1 className="text-xl font-semibold" style={{ color: 'var(--text-primary)' }}>Job unavailable</h1><p className="mt-2" style={{ color: 'var(--text-tertiary)' }}>{error || 'No job details were returned.'}</p><div className="mt-6 flex justify-center gap-3"><Button variant="outline" onClick={() => navigate('/jobs')}>Browse jobs</Button>{jobId && <Button onClick={() => void loadJob()}>Try again</Button>}</div></CardContent></Card></div></div>
  }

  const skillScores = [
    ['Technical match', breakdown.technical_score],
    ['Experience match', breakdown.experience_score],
    ['Behavioral match', breakdown.behavioral_score],
    ['Career match', breakdown.career_score],
  ] as const

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="mx-auto max-w-6xl space-y-6">
        <Link to="/jobs" className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--accent-blue)' }}><ArrowLeft className="h-4 w-4" /> Back to jobs</Link>

        <Card variant="glass-panel">
          <CardContent className="p-6">
            <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-start">
              <div className="min-w-0">
                <div className="mb-2 flex flex-wrap gap-2">{job.portal && <Badge variant="slate">{job.portal}</Badge>}{job.remote_policy && <Badge variant="blue">{job.remote_policy}</Badge>}</div>
                <h1 className="text-2xl font-bold sm:text-3xl" style={{ color: 'var(--text-primary)' }}>{job.title}</h1>
                <p className="mt-2 text-lg" style={{ color: 'var(--text-secondary)' }}>{job.company || 'Company not specified'}</p>
                <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                  {job.location && <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{job.location}</span>}
                  {job.job_type && <span className="inline-flex items-center gap-1.5"><Briefcase className="h-4 w-4" />{job.job_type}</span>}
                  {job.salary_range && <span className="font-medium" style={{ color: 'var(--text-primary)' }}>{job.salary_range}</span>}
                  {job.experience_years != null && <span className="inline-flex items-center gap-1.5"><Clock3 className="h-4 w-4" />{job.experience_years}+ years experience</span>}
                </div>
              </div>
              {breakdown.overall_score != null && <div className="shrink-0 rounded-xl glass-blue p-5 text-center"><div className="text-3xl font-bold" style={{ color: 'var(--accent-blue)' }}>{breakdown.overall_score}%</div><div className="text-xs font-medium" style={{ color: 'var(--accent-blue)' }}>AI match</div>{breakdown.verdict && <div className="mt-1 text-xs" style={{ color: 'var(--accent-blue)' }}>{breakdown.verdict.replace(/_/g, ' ')}</div>}</div>}
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              {!savedJob ? <Button onClick={() => void saveJob()} loading={saving}><Check className="h-4 w-4" /> Save Job</Button> : <Button variant="outline" disabled><Check className="h-4 w-4" /> Saved</Button>}
              <Button variant="outline" onClick={() => void rankJob()} loading={ranking} disabled={!savedJob}><Brain className="h-4 w-4" /> Rank Job</Button>
              <Button variant="outline" onClick={() => void generateDocument('cv')} loading={action === 'cv'}><FileText className="h-4 w-4" /> Generate Tailored CV</Button>
              <Button variant="outline" onClick={() => void generateDocument('cover')} loading={action === 'cover'}><Sparkles className="h-4 w-4" /> Generate Cover Letter</Button>
              <Button onClick={() => void applyToJob()} loading={action === 'apply'}><Send className="h-4 w-4" /> Apply</Button>
              {savedJob && breakdown.overall_score != null && <Button variant="secondary" onClick={() => void triggerAutoApply()} loading={action === 'auto_apply'}><Zap className="h-4 w-4" /> Auto-Apply</Button>}
              <a href={job.url} target="_blank" rel="noreferrer"><Button variant="ghost"><ExternalLink className="h-4 w-4" /> Application URL</Button></a>
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            <Card variant="glass-panel"><CardHeader><CardTitle>Job description</CardTitle></CardHeader><CardContent>{job.description ? <div className="whitespace-pre-wrap text-sm leading-7" style={{ color: 'var(--text-secondary)' }}>{job.description}</div> : <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>No description is available for this posting.</p>}</CardContent></Card>
            {job.key_responsibilities?.length > 0 && <Card variant="glass-panel"><CardHeader><CardTitle>Key responsibilities</CardTitle></CardHeader><CardContent><ul className="list-inside list-disc space-y-2 text-sm" style={{ color: 'var(--text-secondary)' }}>{job.key_responsibilities.map((item, i) => <li key={`${i}-${item}`}>{item}</li>)}</ul></CardContent></Card>}
            {breakdown.overall_score != null && <Card variant="glass-panel"><CardHeader><CardTitle>AI match breakdown</CardTitle></CardHeader><CardContent><div className="grid gap-4 sm:grid-cols-2">{skillScores.map(([label, score]) => <div key={label}><div className="mb-1 flex justify-between text-sm"><span style={{ color: 'var(--text-tertiary)' }}>{label}</span><span className="font-semibold" style={{ color: 'var(--text-primary)' }}>{score == null ? '—' : `${score}%`}</span></div><div className="h-2 overflow-hidden rounded-full" style={{ background: 'var(--accent-slate-bg)' }}><div className="h-full rounded-full" style={{ background: 'var(--accent-blue)', width: `${Math.max(0, Math.min(score || 0, 100))}%` }} /></div></div>)}</div>{(breakdown.strengths?.length > 0 || breakdown.gaps?.length > 0) && <div className="mt-5 grid gap-5 sm:grid-cols-2">{breakdown.strengths?.length > 0 && <div><h3 className="mb-2 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--accent-green)' }}><Award className="h-4 w-4" /> Matching strengths</h3><ul className="space-y-1 text-sm" style={{ color: 'var(--text-secondary)' }}>{breakdown.strengths.map((item, i) => <li key={`${i}-${item}`}>• {item}</li>)}</ul></div>}{breakdown.gaps?.length > 0 && <div><h3 className="mb-2 text-sm font-semibold" style={{ color: 'var(--accent-yellow)' }}>Potential gaps</h3><ul className="space-y-1 text-sm" style={{ color: 'var(--text-secondary)' }}>{breakdown.gaps.map((item, i) => <li key={`${i}-${item}`}>• {item}</li>)}</ul></div>}</div>}</CardContent></Card>}
          </div>

          <div className="space-y-6">
            <Card variant="glass-panel"><CardHeader><CardTitle>Job requirements</CardTitle></CardHeader><CardContent className="space-y-5">
              <div><h3 className="mb-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Required skills</h3>{job.required_skills?.length ? <div className="flex flex-wrap gap-2">{job.required_skills.map((skill) => <Badge key={skill} variant="blue">{skill}</Badge>)}</div> : <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Not specified</p>}</div>
              <div><h3 className="mb-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Preferred skills</h3>{job.preferred_skills?.length ? <div className="flex flex-wrap gap-2">{job.preferred_skills.map((skill) => <Badge key={skill} variant="slate">{skill}</Badge>)}</div> : <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Not specified</p>}</div>
              {job.education_level && <div><h3 className="mb-1 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Education</h3><p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{job.education_level}</p></div>}
              {job.languages_required && Object.keys(job.languages_required).length > 0 && <div><h3 className="mb-1 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Languages</h3><p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{Object.entries(job.languages_required).map(([language, level]) => `${language}${typeof level === 'string' ? ` (${level})` : ''}`).join(', ')}</p></div>}
            </CardContent></Card>

            {!savedJob && <Card variant="glass-panel"><CardContent className="py-5"><p className="mb-3 text-sm" style={{ color: 'var(--text-tertiary)' }}>Save this job to track it and get an AI match score based on your profile.</p><Button className="w-full" onClick={() => void saveJob()} loading={saving}>Save Job</Button></CardContent></Card>}
          </div>
        </div>
      </div>
    </div>
  )
}