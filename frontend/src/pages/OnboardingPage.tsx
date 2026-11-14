import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, FileText, Upload } from 'lucide-react'
import { toast } from 'react-hot-toast'
import { api, pollTaskStatus } from '../lib/api'
import { hasSearchableProfile } from '../lib/profileReadiness'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card'

export function OnboardingPage() {
  const navigate = useNavigate()
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get('/profiles').then((response) => {
      if (hasSearchableProfile(response.data)) navigate('/', { replace: true })
    }).catch((cause) => {
      if (cause?.response?.status !== 404) {
        setError('Could not check your profile. Refresh the page and try again.')
      }
    })
  }, [navigate])

  const createProfileFromResume = async () => {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      const formData = new FormData()
      formData.append('file', file)
      const uploaded = await api.post('/profiles/resumes', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })

      const parseResponse = await api.post(`/profiles/resumes/${uploaded.data.id}/parse`)
      const parsed = await pollTaskStatus(parseResponse.data.job_id)
      if (parsed.result?.status === 'error') {
        throw new Error(parsed.result.message || 'Resume parsing failed')
      }

      const profileJobId = parsed.result?.next_job_id
      if (profileJobId) {
        const profileTask = await pollTaskStatus(profileJobId)
        if (profileTask.result?.status === 'error') {
          throw new Error(profileTask.result.message || 'Could not create your profile')
        }
      } else {
        const createResponse = await api.post(`/profiles/resumes/${uploaded.data.id}/create-profile`)
        const profileTask = await pollTaskStatus(createResponse.data.job_id)
        if (profileTask.result?.status === 'error') {
          throw new Error(profileTask.result.message || 'Could not create your profile')
        }
      }

      await api.get('/profiles')
      toast.success('Profile created. Discovering jobs is ready.')
      navigate('/jobs', { replace: true })
    } catch (cause: any) {
      const message = cause?.response?.data?.detail || cause?.message || 'Could not process this resume.'
      setError(message)
      toast.error(message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-[70vh] flex items-center justify-center">
      <Card variant="glass-panel" className="w-full max-w-2xl">
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 rounded-2xl p-3 icon-bg-blue"><FileText className="h-7 w-7" /></div>
          <CardTitle className="text-2xl">Start with your resume</CardTitle>
          <CardDescription>We’ll read it, build your candidate profile, then find jobs that match.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <label className="block cursor-pointer rounded-xl border-2 border-dashed p-8 text-center" style={{ borderColor: 'var(--glass-border)' }}>
            <Upload className="mx-auto mb-3 h-8 w-8" />
            <span className="block font-medium">{file ? file.name : 'Choose a resume (PDF, DOCX, or TXT)'}</span>
            <span className="mt-1 block text-sm" style={{ color: 'var(--text-tertiary)' }}>Maximum file size: 10 MB</span>
            <input
              type="file"
              accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
              className="sr-only"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
            />
          </label>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          <Button className="w-full" size="lg" disabled={!file || busy} loading={busy} onClick={createProfileFromResume}>
            Upload and create profile <ArrowRight className="ml-2 h-4 w-4" />
          </Button>
          <p className="text-center text-xs" style={{ color: 'var(--text-tertiary)' }}>
            Your resume is only used to create your profile and tailor job matches.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
