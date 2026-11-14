import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, pollTaskStatus, type TaskResult } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '../components/ui/Card'
import { Plus, Trash2, FileText, Download, Upload, Brain } from 'lucide-react'
import { toast } from 'react-hot-toast'
import type { Profile, EducationEntry, ExperienceEntry } from '../types'

const educationSchema = z.object({
  degree: z.string().min(1, 'Degree is required'),
  field: z.string().min(1, 'Field is required'),
  institution: z.string().min(1, 'Institution is required'),
  year_start: z.number().min(1950).max(new Date().getFullYear()),
  year_end: z.number().min(1950).max(new Date().getFullYear() + 10),
  thesis: z.string().optional(),
  topics: z.array(z.string()).optional(),
})

const experienceSchema = z.object({
  title: z.string().min(1, 'Title is required'),
  company: z.string().min(1, 'Company is required'),
  location: z.string().min(1, 'Location is required'),
  start_date: z.string().min(1, 'Start date is required'),
  end_date: z.string().min(1, 'End date is required'),
  responsibilities: z.array(z.string()).optional(),
  achievements: z.array(z.string()).optional(),
})

const profileSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  location: z.string().optional(),
  languages: z.array(z.string()).optional(),
  cv_language: z.string().optional(),
  employment_status: z.string().optional(),
  linkedin_headline: z.string().optional(),
  education: z.array(educationSchema).optional(),
  experience: z.array(experienceSchema).optional(),
  technical_skills: z.array(z.string()).optional(),
  certifications: z.array(z.string()).optional(),
  publications: z.array(z.any()).optional(),
  awards: z.array(z.string()).optional(),
  behavioral_traits: z.array(z.object({ trait: z.string(), description: z.string() })).optional(),
  strengths: z.array(z.string()).optional(),
  growth_areas: z.array(z.string()).optional(),
  ideal_environment: z.array(z.string()).optional(),
  passions: z.array(z.string()).optional(),
  target_sectors: z.array(z.object({ sector: z.string(), example_companies: z.array(z.string()) })).optional(),
  dealbreakers: z.array(z.string()).optional(),
})

type ProfileForm = z.infer<typeof profileSchema>

type ProfileField = keyof ProfileForm

export function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [resumes, setResumes] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [activeTab, setActiveTab] = useState<'profile' | 'resumes'>('profile')
  const [parsingResume, setParsingResume] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      name: '',
      location: '',
      languages: [],
      cv_language: 'en',
      employment_status: '',
      linkedin_headline: '',
      education: [],
      experience: [],
      technical_skills: [],
      certifications: [],
      publications: [],
      awards: [],
      behavioral_traits: [],
      strengths: [],
      growth_areas: [],
      ideal_environment: [],
      passions: [],
      target_sectors: [],
      dealbreakers: [],
    },
  })

  const educationEntries = (watch('education') as EducationEntry[]) || []
  const experienceEntries = (watch('experience') as ExperienceEntry[]) || []

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [profileResult, resumesResult] = await Promise.allSettled([
          api.get('/profiles'),
          api.get('/profiles/resumes'),
        ])
        const profileRes = profileResult.status === 'fulfilled' ? profileResult.value : null
        const resumesRes = resumesResult.status === 'fulfilled' ? resumesResult.value : null
        setProfile(profileRes?.data || null)
        setResumes(resumesRes?.data.resumes || [])

        if (profileRes?.data) {
          setValue('name', profileRes.data.name)
          setValue('location', profileRes.data.location || '')
          setValue('languages', profileRes.data.languages || [])
          setValue('cv_language', profileRes.data.cv_language || 'en')
          setValue('employment_status', profileRes.data.employment_status || '')
          setValue('linkedin_headline', profileRes.data.linkedin_headline || '')
          setValue('education', profileRes.data.education || [])
          setValue('experience', profileRes.data.experience || [])
          setValue('technical_skills', profileRes.data.technical_skills || [])
          setValue('certifications', profileRes.data.certifications || [])
          setValue('publications', profileRes.data.publications || [])
          setValue('awards', profileRes.data.awards || [])
          setValue('behavioral_traits', profileRes.data.behavioral_traits || [])
          setValue('strengths', profileRes.data.strengths || [])
          setValue('growth_areas', profileRes.data.growth_areas || [])
          setValue('ideal_environment', profileRes.data.ideal_environment || [])
          setValue('passions', profileRes.data.passions || [])
          setValue('target_sectors', profileRes.data.target_sectors || [])
          setValue('dealbreakers', profileRes.data.dealbreakers || [])
        }
      } catch (error) {
        console.error('Failed to fetch profile:', error)
      } finally {
        setLoading(false)
      }
    }

    fetchData()
  }, [setValue])

  const onSubmit = async (data: ProfileForm) => {
    setSaving(true)
    try {
      if (profile) {
        await api.patch('/profiles', data)
        toast.success('Profile updated')
      } else {
        await api.post('/profiles', data)
        toast.success('Profile created')
      }
      const updated = await api.get('/profiles')
      setProfile(updated.data)
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to save profile'
      toast.error(message)
    } finally {
      setSaving(false)
    }
  }

  const addArrayItem = (field: ProfileField, item: any) => {
    const current = (watch(field) as any[]) || []
    setValue(field, [...current, item])
  }

  const removeArrayItem = (field: ProfileField, index: number) => {
    const current = (watch(field) as any[]) || []
    setValue(field, current.filter((_: any, i: number) => i !== index))
  }

  const handleTaskCompletion = async (
    jobId: string,
    loadingMessage: string,
    onSuccess: (result?: TaskResult) => void | Promise<void>,
    onError?: (msg: string) => void | Promise<void>
  ) => {
    try {
      // Show loading toast once
      toast.loading(loadingMessage, { id: jobId })

      const result = await pollTaskStatus(jobId)
      toast.dismiss(jobId)

      if (result.status === 'finished' && result.result?.status !== 'error') {
        await onSuccess(result)
      } else if (onError) {
        await onError(result.error || result.result?.message || 'Task failed')
      }
    } catch (error: unknown) {
      toast.dismiss(jobId)
      const message = error instanceof Error ? error.message : 'Task failed'
      if (onError) await onError(message)
    }
  }

  const handleParseResume = async (resumeId: string) => {
    setParsingResume(resumeId)
    try {
      const response = await api.post(`/profiles/resumes/${resumeId}/parse`)
      if (response.status === 200 && response.data.status === 'queued') {
        await handleTaskCompletion(
          response.data.job_id,
          'Parsing resume...',
          async (parseResult) => {
            const profileJobId = parseResult?.result?.next_job_id
            if (profileJobId) {
              const profileTask = await pollTaskStatus(profileJobId)
              if (profileTask.result?.status === 'error') {
                throw new Error(profileTask.result.message || 'Profile creation failed')
              }
            }
            toast.success('Resume parsed successfully', { id: response.data.job_id })
            // Refresh resumes to show parsed data and updated status
            const resumesRes = await api.get('/profiles/resumes')
            setResumes(resumesRes.data.resumes)
            // Also refresh profile since parse_resume_task chains to create_profile_from_resume_task
            // which creates/updates the profile in the background
            const profileRes = await api.get('/profiles')
            setProfile(profileRes.data)
            // Update form with new profile data
            if (profileRes.data) {
              setValue('name', profileRes.data.name)
              setValue('location', profileRes.data.location || '')
              setValue('languages', profileRes.data.languages || [])
              setValue('cv_language', profileRes.data.cv_language || 'en')
              setValue('employment_status', profileRes.data.employment_status || '')
              setValue('linkedin_headline', profileRes.data.linkedin_headline || '')
              setValue('education', profileRes.data.education || [])
              setValue('experience', profileRes.data.experience || [])
              setValue('technical_skills', profileRes.data.technical_skills || [])
              setValue('certifications', profileRes.data.certifications || [])
              setValue('publications', profileRes.data.publications || [])
              setValue('awards', profileRes.data.awards || [])
              setValue('behavioral_traits', profileRes.data.behavioral_traits || [])
              setValue('strengths', profileRes.data.strengths || [])
              setValue('growth_areas', profileRes.data.growth_areas || [])
              setValue('ideal_environment', profileRes.data.ideal_environment || [])
              setValue('passions', profileRes.data.passions || [])
              setValue('target_sectors', profileRes.data.target_sectors || [])
              setValue('dealbreakers', profileRes.data.dealbreakers || [])
            }
            setParsingResume(null)
          },
          async (msg) => {
            toast.error(`Parse failed: ${msg}`, { id: response.data.job_id })
            setParsingResume(null)
          }
        )
      } else {
        // Handle unexpected response status
        const errorMsg = response.data?.detail || response.data?.message || 'Failed to parse resume'
        toast.error(errorMsg)
        setParsingResume(null)
      }
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to parse resume'
      toast.error(message)
      setParsingResume(null)
    }
  }

  const handleCreateProfileFromResume = async (resumeId: string) => {
    setParsingResume(resumeId)
    try {
      const response = await api.post(`/profiles/resumes/${resumeId}/create-profile`)
      if (response.status === 200 && response.data.status === 'queued') {
        await handleTaskCompletion(
          response.data.job_id,
          'Creating profile from resume...',
          async () => {
            toast.success('Profile created from resume', { id: response.data.job_id })
            const profileRes = await api.get('/profiles')
            setProfile(profileRes.data)
            // Update form with new profile data
            if (profileRes.data) {
              setValue('name', profileRes.data.name)
              setValue('location', profileRes.data.location || '')
              setValue('languages', profileRes.data.languages || [])
              setValue('cv_language', profileRes.data.cv_language || 'en')
              setValue('employment_status', profileRes.data.employment_status || '')
              setValue('linkedin_headline', profileRes.data.linkedin_headline || '')
              setValue('education', profileRes.data.education || [])
              setValue('experience', profileRes.data.experience || [])
              setValue('technical_skills', profileRes.data.technical_skills || [])
              setValue('certifications', profileRes.data.certifications || [])
              setValue('publications', profileRes.data.publications || [])
              setValue('awards', profileRes.data.awards || [])
              setValue('behavioral_traits', profileRes.data.behavioral_traits || [])
              setValue('strengths', profileRes.data.strengths || [])
              setValue('growth_areas', profileRes.data.growth_areas || [])
              setValue('ideal_environment', profileRes.data.ideal_environment || [])
              setValue('passions', profileRes.data.passions || [])
              setValue('target_sectors', profileRes.data.target_sectors || [])
              setValue('dealbreakers', profileRes.data.dealbreakers || [])
            }
            setParsingResume(null)
          },
          async (msg) => {
            toast.error(`Profile creation failed: ${msg}`, { id: response.data.job_id })
            setParsingResume(null)
          }
        )
      } else {
        // Handle unexpected response status
        const errorMsg = response.data?.detail || response.data?.message || 'Failed to create profile from resume'
        toast.error(errorMsg)
        setParsingResume(null)
      }
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to create profile from resume'
      toast.error(message)
      setParsingResume(null)
    }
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
            <h1 className="page-title">Profile</h1>
            <p className="page-description">Manage your candidate profile and resumes</p>
          </div>
        </div>

        {/* Tabs */}
        <div className="tabs-list" role="tablist">
          <button
            onClick={() => setActiveTab('profile')}
            className={`tabs-trigger ${activeTab === 'profile' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'profile'}
          >
            Profile
          </button>
          <button
            onClick={() => setActiveTab('resumes')}
            className={`tabs-trigger ${activeTab === 'resumes' ? 'tabs-trigger-active' : ''}`}
            role="tab"
            aria-selected={activeTab === 'resumes'}
          >
            Resumes
          </button>
        </div>

        {activeTab === 'profile' && (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Basic Information</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <Input label="Full Name" error={errors.name?.message} {...register('name')} />
                <Input label="Location" {...register('location')} />
                <Input label="LinkedIn Headline" {...register('linkedin_headline')} />
                <div className="form-row">
                  <Input label="Employment Status" {...register('employment_status')} />
                  <Input label="CV Language" {...register('cv_language')} />
                </div>
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Languages</CardTitle>
                  <Button type="button" variant="ghost" size="sm" onClick={() => addArrayItem('languages', '')}>
                    <Plus className="h-4 w-4 mr-1" /> Add
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                {(watch('languages') as string[])?.map((lang: string, index: number) => (
                  <div key={index} className="flex gap-2 mb-2">
                    <Input
                      placeholder="Language (e.g., English - C2)"
                      value={lang}
                      onChange={(e) => {
                        const current = (watch('languages') as string[]) || []
                        current[index] = e.target.value
                        setValue('languages', [...current])
                      }}
                    />
                    <Button type="button" variant="ghost" size="sm" onClick={() => removeArrayItem('languages', index)}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Education</CardTitle>
                  <Button type="button" variant="ghost" size="sm" onClick={() => addArrayItem('education', { degree: '', field: '', institution: '', year_start: new Date().getFullYear(), year_end: new Date().getFullYear(), topics: [] })}>
                    <Plus className="h-4 w-4 mr-1" /> Add
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                {educationEntries.map((edu: EducationEntry, index: number) => (
                  <div key={index} className="glass-subtle p-4 mb-4 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>Education #{index + 1}</h4>
                      <Button type="button" variant="ghost" size="sm" onClick={() => removeArrayItem('education', index)}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    <div className="form-row">
                      <Input label="Degree" value={edu.degree} onChange={(e) => updateEducation(index, 'degree', e.target.value)} />
                      <Input label="Field" value={edu.field} onChange={(e) => updateEducation(index, 'field', e.target.value)} />
                    </div>
                    <div className="form-row-3">
                      <Input label="Institution" value={edu.institution} onChange={(e) => updateEducation(index, 'institution', e.target.value)} />
                      <Input label="Start Year" type="number" value={edu.year_start} onChange={(e) => updateEducation(index, 'year_start', parseInt(e.target.value))} />
                      <Input label="End Year" type="number" value={edu.year_end} onChange={(e) => updateEducation(index, 'year_end', parseInt(e.target.value))} />
                    </div>
                    <Input label="Thesis (optional)" value={edu.thesis || ''} onChange={(e) => updateEducation(index, 'thesis', e.target.value)} />
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Experience</CardTitle>
                  <Button type="button" variant="ghost" size="sm" onClick={() => addArrayItem('experience', { title: '', company: '', location: '', start_date: '', end_date: '', responsibilities: [], achievements: [] })}>
                    <Plus className="h-4 w-4 mr-1" /> Add
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                {experienceEntries.map((exp: ExperienceEntry, index: number) => (
                  <div key={index} className="glass-subtle p-4 mb-4 rounded-xl transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="font-medium" style={{ color: 'var(--text-primary)' }}>Experience #{index + 1}</h4>
                      <Button type="button" variant="ghost" size="sm" onClick={() => removeArrayItem('experience', index)}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    <div className="form-row-3">
                      <Input label="Title" value={exp.title} onChange={(e) => updateExperience(index, 'title', e.target.value)} />
                      <Input label="Company" value={exp.company} onChange={(e) => updateExperience(index, 'company', e.target.value)} />
                      <Input label="Location" value={exp.location} onChange={(e) => updateExperience(index, 'location', e.target.value)} />
                    </div>
                    <div className="form-row">
                      <Input label="Start Date" value={exp.start_date} onChange={(e) => updateExperience(index, 'start_date', e.target.value)} />
                      <Input label="End Date" value={exp.end_date} onChange={(e) => updateExperience(index, 'end_date', e.target.value)} />
                    </div>
                    <div className="form-row">
                      <div>
                        <label className="label-base">Responsibilities</label>
                        <textarea
                          className="input-base"
                          rows={3}
                          value={exp.responsibilities?.join('\n') || ''}
                          onChange={(e) => updateExperience(index, 'responsibilities', e.target.value.split('\n').filter(Boolean))}
                        />
                      </div>
                      <div>
                        <label className="label-base">Achievements</label>
                        <textarea
                          className="input-base"
                          rows={3}
                          value={exp.achievements?.join('\n') || ''}
                          onChange={(e) => updateExperience(index, 'achievements', e.target.value.split('\n').filter(Boolean))}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card variant="glass-panel">
              <CardHeader>
                <CardTitle>Skills & Keywords</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <label className="label-base">Technical Skills (comma-separated)</label>
                  <Input
                    placeholder="Python, React, SQL, AWS..."
                    value={(watch('technical_skills') as string[])?.join(', ') || ''}
                    onChange={(e) => setValue('technical_skills', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
                  />
                </div>
                <div>
                  <label className="label-base">Certifications (comma-separated)</label>
                  <Input
                    placeholder="AWS Solutions Architect, PMP..."
                    value={(watch('certifications') as string[])?.join(', ') || ''}
                    onChange={(e) => setValue('certifications', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
                  />
                </div>
              </CardContent>
            </Card>

            <CardFooter className="flex justify-end">
              <Button type="submit" loading={saving} size="lg">
                Save Profile
              </Button>
            </CardFooter>
          </form>
        )}

        {activeTab === 'resumes' && (
          <div className="space-y-6">
            <Card variant="glass-panel">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Uploaded Resumes</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                <div className="glass-subtle border-2 border-dashed rounded-xl p-8 text-center mb-6" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                  <Upload className="h-12 w-12 mx-auto mb-3" style={{ color: 'var(--text-muted)' }} />
                  <p className="mb-2" style={{ color: 'var(--text-tertiary)' }}>Drag and drop or click to upload resume (PDF, DOCX, TXT)</p>
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt"
                    className="hidden"
                    id="resume-upload"
                    onChange={handleResumeUpload}
                  />
                  <label htmlFor="resume-upload" className="cursor-pointer">
                    <Button variant="outline" as="span">Choose File</Button>
                  </label>
                </div>

                {resumes.length === 0 ? (
                  <p className="text-center py-8" style={{ color: 'var(--text-tertiary)' }}>No resumes uploaded yet</p>
                ) : (
                  <div className="space-y-3">
                    {resumes.map((resume) => (
                      <div key={resume.id} className="glass-subtle p-4 transition-all hover:glass-panel" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                        <div className="flex items-center justify-between p-4">
                          <div className="flex items-center gap-4">
                            <div className="p-2 icon-bg-slate rounded-lg">
                              <FileText className="h-6 w-6" style={{ color: 'var(--accent-slate)' }} />
                            </div>
                            <div>
                              <p className="font-medium" style={{ color: 'var(--text-primary)' }}>{resume.original_filename}</p>
                              <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                                {(resume.file_size / 1024).toFixed(1)} KB • {resume.is_processed ? 'Processed' : 'Pending'}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <Button variant="ghost" size="sm" onClick={() => handleParseResume(resume.id)} disabled={parsingResume === resume.id} loading={parsingResume === resume.id}>
                              <Brain className="h-4 w-4 mr-1" /> Parse
                            </Button>
                            {!profile && (
                              <Button variant="ghost" size="sm" onClick={() => handleCreateProfileFromResume(resume.id)} disabled={parsingResume === resume.id} loading={parsingResume === resume.id}>
                                <Plus className="h-4 w-4 mr-1" /> Create Profile
                              </Button>
                            )}
                            <Button variant="ghost" size="sm">
                              <Download className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="sm" className="text-red-600" onClick={() => handleDeleteResume(resume.id)}>
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  )

  function updateEducation(index: number, field: string, value: any) {
    const current = (watch('education') as EducationEntry[]) || []
    current[index] = { ...current[index], [field]: value }
    setValue('education', [...current])
  }

  function updateExperience(index: number, field: string, value: any) {
    const current = (watch('experience') as ExperienceEntry[]) || []
    current[index] = { ...current[index], [field]: value }
    setValue('experience', [...current])
  }

  async function handleResumeUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return

    const formData = new FormData()
    formData.append('file', file)

    try {
      const res = await api.post('/profiles/resumes', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      toast.success('Resume uploaded')
      setResumes([res.data, ...resumes])
      await handleParseResume(res.data.id)
    } catch (error) {
      toast.error('Failed to upload resume')
    }
    e.target.value = ''
  }

  async function handleDeleteResume(id: string) {
    if (!confirm('Delete this resume?')) return
    try {
      await api.delete(`/profiles/resumes/${id}`)
      toast.success('Resume deleted')
      setResumes(resumes.filter(r => r.id !== id))
    } catch {
      toast.error('Failed to delete resume')
    }
  }
}
