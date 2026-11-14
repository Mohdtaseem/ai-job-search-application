import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { jobSourcesApi, type JobSource, type DiscoveryResult } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Select } from '../components/ui/Select'
import { Plus, Trash2, Edit, Play, Loader2, Search, Rss, Database, AlertCircle, CheckCircle, X } from 'lucide-react'
import { toast } from 'react-hot-toast'

const sourceTypeSchema = z.enum(['rss', 'api', 'search'])

const createSourceSchema = z.object({
  name: z.string().min(1, 'Name is required').max(100),
  source_type: sourceTypeSchema,
  url: z.string().url('Invalid URL'),
  headers: z.record(z.string()).optional().default({}),
  params: z.record(z.string()).optional().default({}),
  search_query: z.string().max(500).optional().nullable(),
  max_results: z.number().min(1).max(100).optional().default(20),
  is_active: z.boolean().optional().default(true),
}).refine(
  (data) => {
    // Search sources require search_query
    if (data.source_type === 'search' && !data.search_query) {
      return false
    }
    return true
  },
  {
    message: 'Search query is required for search sources',
    path: ['search_query'],
  }
)

type CreateSourceForm = z.infer<typeof createSourceSchema>

const updateSourceSchema = z.object({
  name: z.string().min(1, 'Name is required').max(100).optional(),
  url: z.string().url('Invalid URL').optional(),
  headers: z.record(z.string()).optional(),
  params: z.record(z.string()).optional(),
  search_query: z.string().max(500).optional().nullable(),
  max_results: z.number().min(1).max(100).optional(),
  is_active: z.boolean().optional(),
})

type UpdateSourceForm = z.infer<typeof updateSourceSchema>

const sourceTypeLabels: Record<string, string> = {
  rss: 'RSS Feed',
  api: 'API Endpoint',
  search: 'Search Query',
}

const sourceTypeIcons: Record<string, React.ReactNode> = {
  rss: <Rss className="h-4 w-4" />,
  api: <Database className="h-4 w-4" />,
  search: <Search className="h-4 w-4" />,
}

export function JobSourcesPage() {
  const [sources, setSources] = useState<JobSource[]>([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [discoveringId, setDiscoveringId] = useState<string | null>(null)
  const [showCreateModal, setShowCreateModal] = useState(false)

  const {
    register: createRegister,
    handleSubmit: createHandleSubmit,
    reset: createReset,
    watch: createWatch,
    setValue: createSetValue,
    formState: { errors: createErrors },
  } = useForm<CreateSourceForm>({
    resolver: zodResolver(createSourceSchema),
    defaultValues: {
      source_type: 'rss',
      headers: {},
      params: {},
      max_results: 20,
      is_active: true,
    },
  })

  const {
    register: editRegister,
    handleSubmit: editHandleSubmit,
    reset: editReset,
    setValue: editSetValue,
    watch: editWatch,
    formState: { errors: editErrors },
  } = useForm<UpdateSourceForm>({
    resolver: zodResolver(updateSourceSchema),
  })

  useEffect(() => {
    fetchSources()
  }, [])

  const fetchSources = async () => {
    setLoading(true)
    try {
      const res = await jobSourcesApi.list()
      setSources(res.data)
    } catch (error) {
      toast.error('Failed to load job sources')
    } finally {
      setLoading(false)
    }
  }

  const handleCreateSubmit = async (data: CreateSourceForm) => {
    setCreating(true)
    try {
      const apiData = {
        ...data,
        search_query: data.search_query || undefined,
      }
      await jobSourcesApi.create(apiData)
      toast.success('Job source created')
      createReset()
      setShowCreateModal(false)
      fetchSources()
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to create job source'
      toast.error(message)
    } finally {
      setCreating(false)
    }
  }

  const handleEditSubmit = async (data: UpdateSourceForm, sourceId: string) => {
    try {
      const apiData = {
        ...data,
        search_query: data.search_query || undefined,
      }
      await jobSourcesApi.update(sourceId, apiData)
      toast.success('Job source updated')
      setEditingId(null)
      fetchSources()
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to update job source'
      toast.error(message)
    }
  }

  const handleDelete = async (sourceId: string) => {
    if (!confirm('Delete this job source?')) return
    try {
      await jobSourcesApi.delete(sourceId)
      toast.success('Job source deleted')
      fetchSources()
    } catch {
      toast.error('Failed to delete job source')
    }
  }

  const handleDiscover = async (source: JobSource) => {
    setDiscoveringId(source.id)
    try {
      const res = await jobSourcesApi.discover(source.id)
      const result = res.data as DiscoveryResult
      if (result.status === 'completed') {
        toast.success(`Discovered ${result.jobs_discovered} jobs, saved ${result.jobs_saved}`)
      } else if (result.errors && result.errors.length > 0) {
        toast.error(result.errors.join(', '))
      }
      fetchSources()
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Discovery failed'
      toast.error(message)
    } finally {
      setDiscoveringId(null)
    }
  }

  const handleStartEdit = (source: JobSource) => {
    editReset({
      name: source.name,
      url: source.url,
      headers: source.headers,
      params: source.params,
      search_query: source.search_query,
      max_results: source.max_results,
      is_active: source.is_active,
    })
    setEditingId(source.id)
  }

  const getStatusBadge = (source: JobSource) => {
    if (!source.is_active) {
      return <Badge variant="slate" className="text-xs">Inactive</Badge>
    }
    if (source.last_checked) {
      const lastChecked = new Date(source.last_checked)
      const now = new Date()
      const diffHours = (now.getTime() - lastChecked.getTime()) / (1000 * 60 * 60)
      if (diffHours < 1) {
        return <Badge variant="green" className="text-xs">Active</Badge>
      } else if (diffHours < 24) {
        return <Badge variant="yellow" className="text-xs">Stale</Badge>
      }
      return <Badge variant="orange" className="text-xs">Outdated</Badge>
    }
    return <Badge variant="blue" className="text-xs">Never Run</Badge>
  }

  const getErrorMessage = (source: JobSource) => {
    if (source.source_type === 'search') {
      if (!source.search_query) {
        return 'Missing search query'
      }
    }
    if (source.source_type === 'api' && (!source.headers || Object.keys(source.headers).length === 0)) {
      // API sources may need auth headers - just a warning, not an error
    }
    return null
  }

  return (
    <div className="glass-shell animate-fade-in" style={{ padding: 'var(--space-6)', maxWidth: '80rem', margin: '0 auto' }}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="page-title">Job Sources</h1>
            <p className="page-description">Configure automated job discovery from RSS feeds, APIs, and search queries</p>
          </div>
          <Button onClick={() => setShowCreateModal(true)} variant="primary">
            <Plus className="h-4 w-4 mr-1" /> Add Source
          </Button>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64">
            <div className="loading-spinner" />
          </div>
        ) : sources.length === 0 ? (
          <Card variant="glass-panel">
            <CardContent className="py-12 empty-state">
              <div className="empty-state-icon icon-bg-slate">
                <Search className="h-8 w-8" style={{ color: 'var(--accent-slate)' }} />
              </div>
              <h3 className="empty-state-title">No job sources configured</h3>
              <p className="empty-state-description">Add a job source to start automated job discovery</p>
              <Button onClick={() => setShowCreateModal(true)} variant="primary">
                <Plus className="h-4 w-4 mr-1" /> Add Source
              </Button>
            </CardContent>
          </Card>
        ) : (
          <>
            <Card variant="glass-panel">
              <CardContent className="p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <Button variant="outline" onClick={() => jobSourcesApi.discoverAll().then(() => fetchSources())}>
                      <Play className="h-4 w-4 mr-1" /> Discover All
                    </Button>
                    <Button variant="outline" onClick={() => jobSourcesApi.discoverAllBackground()}>
                      <Loader2 className="h-4 w-4 mr-1" /> Background
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>

            <div className="space-y-4">
              {sources.map((source) => (
                <Card key={source.id} variant={editingId === source.id ? 'glass-blue' : 'glass-panel'} className="transition-all">
                  {editingId === source.id ? (
                    <form onSubmit={editHandleSubmit((data) => handleEditSubmit(data, source.id))} className="p-4 space-y-4 animate-slide-down">
                      <CardHeader>
                        <div className="flex items-center justify-between">
                          <CardTitle>Edit Source</CardTitle>
                          <Button type="button" variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                            <X className="h-4 w-4" />
                          </Button>
                        </div>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <Input
                          label="Name"
                          error={editErrors.name?.message}
                          {...editRegister('name')}
                        />
                        <Input
                          label="URL"
                          error={editErrors.url?.message}
                          {...editRegister('url')}
                        />
                        {source.source_type === 'search' && (
                          <Input
                            label="Search Query"
                            placeholder="e.g., 'software engineer remote python'"
                            error={editErrors.search_query?.message}
                            {...editRegister('search_query')}
                          />
                        )}
                        <div className="form-row">
                          <Input
                            label="Max Results"
                            type="number"
                            min="1"
                            max="100"
                            error={editErrors.max_results?.message}
                            {...editRegister('max_results')}
                          />
                          <Select
                            label="Status"
                            value={editWatch('is_active') ? 'active' : 'inactive'}
                            onValueChange={(value) => editSetValue('is_active', value === 'active')}
                          >
                            <option value="active">Active</option>
                            <option value="inactive">Inactive</option>
                          </Select>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button type="submit" loading={creating} variant="primary">
                            <CheckCircle className="h-4 w-4 mr-1" /> Save
                          </Button>
                          <Button type="button" variant="ghost" onClick={() => setEditingId(null)}>
                            <X className="h-4 w-4 mr-1" /> Cancel
                          </Button>
                        </div>
                      </CardContent>
                    </form>
                  ) : (
                    <>
                      <CardHeader>
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-3">
                            <div className="p-2 rounded-lg icon-bg-blue">
                              {sourceTypeIcons[source.source_type]}
                            </div>
                            <div>
                              <CardTitle className="flex items-center gap-2 text-[var(--text-primary)]">
                                {source.name}
                                <Badge variant="blue" className="text-xs">
                                  {sourceTypeLabels[source.source_type]}
                                </Badge>
                              </CardTitle>
                              <p className="text-sm truncate max-w-md" style={{ color: 'var(--text-tertiary)' }}>{source.url}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            {getStatusBadge(source)}
                            <Button variant="outline" size="sm" onClick={() => handleDiscover(source)} loading={discoveringId === source.id} disabled={!source.is_active}>
                              <Play className="h-4 w-4 mr-1" /> Discover
                            </Button>
                            <Button variant="outline" size="sm" onClick={() => handleStartEdit(source)}>
                              <Edit className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="sm" onClick={() => handleDelete(source.id)}>
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>
                      </CardHeader>
                      <CardContent>
                        {source.source_type === 'search' && source.search_query && (
                          <div className="mb-4 p-3 glass-subtle rounded-xl">
                            <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Search Query:</p>
                            <p className="text-sm font-mono" style={{ color: 'var(--text-primary)' }}>{source.search_query}</p>
                          </div>
                        )}
                        <div className="form-row-3 text-sm">
                          <div>
                            <p style={{ color: 'var(--text-tertiary)' }}>Max Results</p>
                            <p className="font-medium" style={{ color: 'var(--text-primary)' }}>{source.max_results}</p>
                          </div>
                          <div>
                            <p style={{ color: 'var(--text-tertiary)' }}>Status</p>
                            <p className="font-medium" style={{ color: 'var(--text-primary)' }}>{source.is_active ? 'Active' : 'Inactive'}</p>
                          </div>
                          <div>
                            <p style={{ color: 'var(--text-tertiary)' }}>Last Checked</p>
                            <p className="font-medium" style={{ color: 'var(--text-primary)' }}>
                              {source.last_checked ? new Date(source.last_checked).toLocaleString() : 'Never'}
                            </p>
                          </div>
                        </div>
                        {source.headers && Object.keys(source.headers).length > 0 && (
                          <div className="mt-4">
                            <p className="text-sm font-medium mb-2" style={{ color: 'var(--text-secondary)' }}>Headers:</p>
                            <div className="flex flex-wrap gap-2">
                              {Object.entries(source.headers).map(([key, value]) => (
                                <Badge key={key} variant="slate" className="text-xs">
                                  {key}: {value.substring(0, 20)}{value.length > 20 ? '...' : ''}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}
                        {source.params && Object.keys(source.params).length > 0 && (
                          <div className="mt-4">
                            <p className="text-sm font-medium mb-2" style={{ color: 'var(--text-secondary)' }}>Parameters:</p>
                            <div className="flex flex-wrap gap-2">
                              {Object.entries(source.params).map(([key, value]) => (
                                <Badge key={key} variant="slate" className="text-xs">
                                  {key}: {value}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}
                        {getErrorMessage(source) && (
                          <div className="mt-4 p-3 alert alert-red flex items-center gap-2">
                            <AlertCircle className="h-4 w-4 flex-shrink-0" style={{ color: 'inherit' }} />
                            <span className="text-sm">{getErrorMessage(source)}</span>
                          </div>
                        )}
                      </CardContent>
                    </>
                  )}
                </Card>
              ))}
            </div>
          </>
        )}

        {/* Create Modal */}
        {showCreateModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center" style={{
            background: 'rgba(38, 50, 71, 0.25)',
            backdropFilter: 'blur(8px)',
            WebkitBackdropFilter: 'blur(8px)'
          }}>
            <Card variant="glass-strong" className="w-full max-w-2xl max-h-[90vh] overflow-y-auto animate-scale-in">
              <form onSubmit={createHandleSubmit(handleCreateSubmit)} className="p-6 space-y-4">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>Add Job Source</CardTitle>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setShowCreateModal(false)}>
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                  <CardDescription>Configure a new automated job discovery source</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <Input
                    label="Name"
                    placeholder="e.g., RemoteOK RSS, LinkedIn Search"
                    error={createErrors.name?.message}
                    {...createRegister('name')}
                  />
                  <Select
                    label="Source Type"
                    value={createWatch('source_type')}
                    onValueChange={(value) => {
                      createSetValue('source_type', value as 'rss' | 'api' | 'search')
                    }}
                    error={createErrors.source_type?.message}
                  >
                    <option value="rss">RSS Feed</option>
                    <option value="api">API Endpoint</option>
                    <option value="search">Search Query (SerpAPI)</option>
                  </Select>
                  <Input
                    label="URL"
                    placeholder="https://example.com/feed.xml or https://api.example.com/jobs"
                    error={createErrors.url?.message}
                    {...createRegister('url')}
                  />
                  {createWatch('source_type') === 'search' && (
                    <Input
                      label="Search Query"
                      placeholder="e.g., 'software engineer remote python react'"
                      error={createErrors.search_query?.message}
                      {...createRegister('search_query')}
                    />
                  )}
                  <div className="form-row">
                    <Input
                      label="Max Results"
                      type="number"
                      min="1"
                      max="100"
                      error={createErrors.max_results?.message}
                      {...createRegister('max_results')}
                    />
                    <Select
                      label="Status"
                      value={createWatch('is_active') ? 'active' : 'inactive'}
                      onValueChange={(value) => createSetValue('is_active', value === 'active')}
                    >
                      <option value="active">Active</option>
                      <option value="inactive">Inactive</option>
                    </Select>
                  </div>
                  <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                    <p>For <strong>Search</strong> sources: Requires SERPAPI_KEY configured on the server.</p>
                    <p>For <strong>API</strong> sources: Add authentication headers in the JSON fields below.</p>
                  </div>
                  <details className="glass-subtle rounded-xl p-4" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                    <summary className="font-medium cursor-pointer" style={{ color: 'var(--text-primary)' }}>Advanced: Headers (JSON)</summary>
                    <Input
                      label="Headers"
                      placeholder='{"Authorization": "Bearer token"}'
                      value={JSON.stringify(createWatch('headers') || {}, null, 2)}
                      onChange={(e) => {
                        createHandleSubmit(() => {})(e)
                        createRegister('headers').onChange(e)
                      }}
                      className="mt-2 font-mono text-sm"
                      name="headers"
                      ref={createRegister('headers').ref}
                    />
                  </details>
                  <details className="glass-subtle rounded-xl p-4" style={{ borderColor: 'var(--glass-border-subtle)' }}>
                    <summary className="font-medium cursor-pointer" style={{ color: 'var(--text-primary)' }}>Advanced: Parameters (JSON)</summary>
                    <Input
                      label="Parameters"
                      placeholder='{"location": "Remote"}'
                      value={JSON.stringify(createWatch('params') || {}, null, 2)}
                      onChange={(e) => {
                        createHandleSubmit(() => {})(e)
                        createRegister('params').onChange(e)
                      }}
                      className="mt-2 font-mono text-sm"
                      name="params"
                      ref={createRegister('params').ref}
                    />
                  </details>
                </CardContent>
                <CardFooter className="flex justify-end gap-2">
                  <Button type="button" variant="outline" onClick={() => setShowCreateModal(false)}>Cancel</Button>
                  <Button type="submit" loading={creating} variant="primary">
                    <Plus className="h-4 w-4 mr-1" /> Create
                  </Button>
                </CardFooter>
              </form>
            </Card>
          </div>
        )}
      </div>
    </div>
  )
}