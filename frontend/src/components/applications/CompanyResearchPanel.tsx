import { useState, useEffect } from 'react'
import { Building2, Globe, Users, Briefcase, Target, Zap, AlertTriangle, Lightbulb, MessageSquare, Search, Plus, Save, Edit2, Trash2, Loader2, Sparkles, BookOpen, DollarSign, Linkedin, Twitter, Github } from 'lucide-react'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Textarea } from '../ui/Textarea'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../ui/Tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/Select'
import { Label } from '../ui/Label'
import { Separator } from '../ui/Separator'
import { Badge } from '../ui/Badge'
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { toast } from 'react-hot-toast'
import { enhancedApplicationsApi } from '../../lib/api'
import type { CompanyResearch, CompanyResearchCreate, CompanyResearchUpdate, ResearchLink } from '../../types'

interface CompanyResearchPanelProps {
  applicationId: string
  jobTitle?: string
  companyName?: string
}

// Extended type for form data that includes AI fields
interface CompanyResearchFormData extends CompanyResearchCreate {
  ai_summary?: string
  ai_key_insights?: string[]
  ai_interview_tips?: string[]
  ai_questions_to_ask?: string[]
  ai_red_flags?: string[]
}

const DEFAULT_RESEARCH: CompanyResearchFormData = {
  company_name: '',
  company_website: '',
  company_size: '',
  company_industry: '',
  company_description: '',
  company_mission: '',
  company_values: [],
  company_news: [],
  company_culture_notes: '',
  company_tech_stack: [],
  company_competitors: [],
  company_social_links: {},
  research_links: [],
  interview_resources: [],
  salary_data: undefined,
  ai_summary: '',
  ai_key_insights: [],
  ai_interview_tips: [],
  ai_questions_to_ask: [],
  ai_red_flags: [],
}

const COMPANY_SIZES = [
  '1-10',
  '11-50',
  '51-200',
  '201-500',
  '501-1000',
  '1001-5000',
  '5001-10000',
  '10000+',
]

const SOCIAL_PLATFORMS = [
  { key: 'linkedin', label: 'LinkedIn', icon: Linkedin },
  { key: 'twitter', label: 'Twitter/X', icon: Twitter },
  { key: 'github', label: 'GitHub', icon: Github },
  { key: 'website', label: 'Website', icon: Globe },
]

export function CompanyResearchPanel({ applicationId, jobTitle, companyName }: CompanyResearchPanelProps) {
  const [research, setResearch] = useState<CompanyResearch | null>(null)
  const [formData, setFormData] = useState<CompanyResearchFormData>(DEFAULT_RESEARCH)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [editing, setEditing] = useState(false)
  const [activeTab, setActiveTab] = useState<'overview' | 'details' | 'links' | 'ai'>('overview')
  const [newLink, setNewLink] = useState<ResearchLink>({ url: '', title: '', description: '', category: '' })
  const [newValue, setNewValue] = useState('')

  // Load research on mount
  useEffect(() => {
    loadResearch()
  }, [applicationId])

  // Sync form data when research loads
  useEffect(() => {
    if (research) {
      const data: CompanyResearchFormData = {
        company_name: research.company_name,
        company_website: research.company_website || '',
        company_size: research.company_size || '',
        company_industry: research.company_industry || '',
        company_description: research.company_description || '',
        company_mission: research.company_mission || '',
        company_values: research.company_values || [],
        company_news: research.company_news || [],
        company_culture_notes: research.company_culture_notes || '',
        company_tech_stack: research.company_tech_stack || [],
        company_competitors: research.company_competitors || [],
        company_social_links: research.company_social_links || {},
        research_links: research.research_links || [],
        interview_resources: research.interview_resources || [],
        salary_data: research.salary_data || undefined,
        ai_summary: research.ai_summary || '',
        ai_key_insights: research.ai_key_insights || [],
        ai_interview_tips: research.ai_interview_tips || [],
        ai_questions_to_ask: research.ai_questions_to_ask || [],
        ai_red_flags: research.ai_red_flags || [],
      }
      setFormData(data)
    }
  }, [research])

  const loadResearch = async () => {
    try {
      const response = await enhancedApplicationsApi.getResearch(applicationId)
      setResearch(response.data)
    } catch (error: any) {
      if (error.response?.status === 404) {
        // Research doesn't exist yet, that's fine
        setResearch(null)
      } else {
        console.error('Failed to load research:', error)
        toast.error('Failed to load company research')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      if (research) {
        const updateData: CompanyResearchUpdate = { ...formData }
        const response = await enhancedApplicationsApi.updateResearch(applicationId, updateData)
        setResearch(response.data)
        toast.success('Research updated')
      } else {
        // Filter out AI fields for create (they're not in CompanyResearchCreate)
        const { ai_summary, ai_key_insights, ai_interview_tips, ai_questions_to_ask, ai_red_flags, ...createData } = formData
        const response = await enhancedApplicationsApi.createResearch(applicationId, createData)
        setResearch(response.data)
        toast.success('Research created')
      }
      setEditing(false)
    } catch (error) {
      console.error('Failed to save research:', error)
      toast.error('Failed to save research')
    } finally {
      setSaving(false)
    }
  }

  const handleInputChange = (field: keyof CompanyResearchFormData, value: any) => {
    setFormData(prev => ({ ...prev, [field]: value }))
  }

  const handleArrayAdd = (field: keyof CompanyResearchFormData) => {
    if (!newValue.trim()) return
    const current = (formData[field] as string[] | undefined) || []
    if (!current.includes(newValue.trim())) {
      handleInputChange(field, [...current, newValue.trim()])
      setNewValue('')
    }
  }

  const handleArrayRemove = (field: keyof CompanyResearchFormData, value: string) => {
    const current = (formData[field] as string[] | undefined) || []
    handleInputChange(field, current.filter(v => v !== value))
  }

  const handleLinkAdd = () => {
    if (!newLink.url.trim() || !newLink.title.trim()) return
    const current = formData.research_links || []
    handleInputChange('research_links', [...current, { ...newLink }])
    setNewLink({ url: '', title: '', description: '', category: '' })
  }

  const handleLinkRemove = (index: number) => {
    const current = formData.research_links || []
    const updated = current.filter((_, i) => i !== index)
    handleInputChange('research_links', updated)
  }

  const handleSocialChange = (platform: string, value: string) => {
    const current = formData.company_social_links || {}
    handleInputChange('company_social_links', { ...current, [platform]: value })
  }

  const getCompanyName = () => formData.company_name || companyName || 'Company'

  if (loading) {
    return (
      <Card>
        <CardContent className="p-8">
          <div className="flex items-center justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-primary-500" />
              Company Research
            </CardTitle>
            <CardDescription>
              {getCompanyName()} - {jobTitle || 'Application'}
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {!research && !editing && (
              <Button onClick={() => setEditing(true)} size="sm">
                <Plus className="h-4 w-4 mr-1" />
                Create Research
              </Button>
            )}
            {editing && (
              <>
                <Button variant="outline" size="sm" onClick={() => { loadResearch(); setEditing(false); }}>
                  Cancel
                </Button>
                <Button size="sm" onClick={handleSave} disabled={saving}>
                  {saving ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <Save className="h-4 w-4 mr-1" />}
                  {research ? 'Save' : 'Create'}
                </Button>
              </>
            )}
            {!editing && research && (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="sm" className="h-8 w-8 p-0">
                    <span className="text-lg">⋮</span>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onClick={() => setEditing(true)}>
                    <Edit2 className="h-4 w-4 mr-2" /> Edit
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => { if (confirm('Delete this research?')) { /* delete */ }} } className="text-red-600">
                    <Trash2 className="h-4 w-4 mr-2" /> Delete
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-y-auto p-0">
        {(!research && !editing) ? (
          <div className="p-8 text-center text-gray-500">
            <Building2 className="h-12 w-12 mx-auto mb-4 text-gray-300" />
            <p className="mb-4">No company research yet</p>
            <Button onClick={() => setEditing(true)}>
              <Plus className="h-4 w-4 mr-1" />
              Start Research
            </Button>
          </div>
        ) : (
          <>
            <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="border-b">
              <TabsList className="grid w-full grid-cols-4 px-4">
                <TabsTrigger value="overview">Overview</TabsTrigger>
                <TabsTrigger value="details">Details</TabsTrigger>
                <TabsTrigger value="links">Links & Resources</TabsTrigger>
                <TabsTrigger value="ai">AI Insights</TabsTrigger>
              </TabsList>

              <TabsContent value="overview" className="p-4 space-y-6">
                {/* Company Header */}
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <h3 className="text-xl font-bold text-gray-900">{getCompanyName()}</h3>
                    {formData.company_website && (
                      <a href={formData.company_website} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-sm text-primary-600 hover:underline">
                        <Globe className="h-4 w-4" />
                        Website
                      </a>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {formData.company_size && (
                      <Badge variant="outline" className="flex items-center gap-1">
                        <Users className="h-3 w-3" />
                        {formData.company_size}
                      </Badge>
                    )}
                    {formData.company_industry && (
                      <Badge variant="outline" className="flex items-center gap-1">
                        <Briefcase className="h-3 w-3" />
                        {formData.company_industry}
                      </Badge>
                    )}
                  </div>

                  {editing ? (
                    <div className="space-y-3">
                      <div>
                        <Label htmlFor="company_name">Company Name</Label>
                        <Input id="company_name" value={formData.company_name} onChange={e => handleInputChange('company_name', e.target.value)} />
                      </div>
                      <div>
                        <Label htmlFor="company_website">Website</Label>
                        <Input id="company_website" type="url" value={formData.company_website} onChange={e => handleInputChange('company_website', e.target.value)} placeholder="https://company.com" />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <Label htmlFor="company_size">Company Size</Label>
                          <Select value={formData.company_size} onValueChange={v => handleInputChange('company_size', v)}>
                            <SelectTrigger><SelectValue placeholder="Select size" /></SelectTrigger>
                            <SelectContent>
                              {COMPANY_SIZES.map(size => <SelectItem key={size} value={size}>{size}</SelectItem>)}
                            </SelectContent>
                          </Select>
                        </div>
                        <div>
                          <Label htmlFor="company_industry">Industry</Label>
                          <Input id="company_industry" value={formData.company_industry} onChange={e => handleInputChange('company_industry', e.target.value)} placeholder="e.g., FinTech, SaaS, Healthcare" />
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="grid grid-cols-2 gap-3 text-sm">
                      {formData.company_website && (
                        <div>
                          <span className="text-gray-500">Website:</span>
                          <a href={formData.company_website} target="_blank" rel="noopener noreferrer" className="ml-1 text-primary-600 hover:underline break-all">{formData.company_website}</a>
                        </div>
                      )}
                      {formData.company_size && (
                        <div><span className="text-gray-500">Size:</span> <span className="ml-1">{formData.company_size}</span></div>
                      )}
                      {formData.company_industry && (
                        <div><span className="text-gray-500">Industry:</span> <span className="ml-1">{formData.company_industry}</span></div>
                      )}
                    </div>
                  )}
                </div>

                <Separator />

                {/* Description & Mission */}
                <div className="space-y-4">
                  {formData.company_description && (
                    <div>
                      <h4 className="font-medium text-gray-700 mb-1 flex items-center gap-1">
                        <Target className="h-4 w-4" />
                        Description
                      </h4>
                      {editing ? (
                        <Textarea value={formData.company_description} onChange={e => handleInputChange('company_description', e.target.value)} rows={3} placeholder="Company description..." />
                      ) : (
                        <p className="text-gray-600 whitespace-pre-wrap">{formData.company_description}</p>
                      )}
                    </div>
                  )}

                  {formData.company_mission && (
                    <div>
                      <h4 className="font-medium text-gray-700 mb-1 flex items-center gap-1">
                        <Zap className="h-4 w-4" />
                        Mission
                      </h4>
                      {editing ? (
                        <Textarea value={formData.company_mission} onChange={e => handleInputChange('company_mission', e.target.value)} rows={2} placeholder="Company mission..." />
                      ) : (
                        <p className="text-gray-600 whitespace-pre-wrap">{formData.company_mission}</p>
                      )}
                    </div>
                  )}

                  {formData.company_culture_notes && (
                    <div>
                      <h4 className="font-medium text-gray-700 mb-1 flex items-center gap-1">
                        <Users className="h-4 w-4" />
                        Culture Notes
                      </h4>
                      {editing ? (
                        <Textarea value={formData.company_culture_notes} onChange={e => handleInputChange('company_culture_notes', e.target.value)} rows={3} placeholder="Culture observations..." />
                      ) : (
                        <p className="text-gray-600 whitespace-pre-wrap">{formData.company_culture_notes}</p>
                      )}
                    </div>
                  )}

                  {editing && !formData.company_description && !formData.company_mission && !formData.company_culture_notes && (
                    <Button variant="outline" size="sm" onClick={() => {}}>
                      <Plus className="h-4 w-4 mr-1" />
                      Add Description/Mission/Culture
                    </Button>
                  )}
                </div>
              </TabsContent>

              <TabsContent value="details" className="p-4 space-y-6">
                {/* Values */}
                <ArrayFieldEditor
                  label="Company Values"
                  icon={Target}
                  field="company_values"
                  value={formData.company_values || []}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('company_values')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., Innovation, Customer Obsession, Integrity"
                />

                {/* Tech Stack */}
                <ArrayFieldEditor
                  label="Tech Stack"
                  icon={Zap}
                  field="company_tech_stack"
                  value={formData.company_tech_stack || []}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('company_tech_stack')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., React, Node.js, PostgreSQL, AWS"
                />

                {/* Competitors */}
                <ArrayFieldEditor
                  label="Competitors"
                  icon={Briefcase}
                  field="company_competitors"
                  value={formData.company_competitors || []}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('company_competitors')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., Competitor Inc, Rival Corp"
                />

                {/* Social Links */}
                <div>
                  <h4 className="font-medium text-gray-700 mb-3 flex items-center gap-1">
                    <Globe className="h-4 w-4" />
                    Social Links
                  </h4>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    {SOCIAL_PLATFORMS.map(({ key, label, icon: Icon }) => (
                      <div key={key} className="relative">
                        <Label htmlFor={`social_${key}`} className="block text-xs font-medium text-gray-500 mb-1 flex items-center gap-1">
                          <Icon className="h-3 w-3" />
                          {label}
                        </Label>
                        {editing ? (
                          <Input
                            id={`social_${key}`}
                            value={(formData.company_social_links || {})[key] || ''}
                            onChange={e => handleSocialChange(key, e.target.value)}
                            placeholder={`https://${key}.com/...`}
                          />
                        ) : (
                          (formData.company_social_links || {})[key] && (
                            <a href={(formData.company_social_links || {})[key]!} target="_blank" rel="noopener noreferrer" className="text-sm text-primary-600 hover:underline break-all">
                              {(formData.company_social_links || {})[key]}
                            </a>
                          )
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* News */}
                <ArrayFieldEditor
                  label="Recent News"
                  icon={BookOpen}
                  field="company_news"
                  value={(formData.company_news || []).map(n => typeof n === 'string' ? n : JSON.stringify(n))}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('company_news')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="Paste news article URL or summary"
                  isObjectArray={true}
                />
              </TabsContent>

              <TabsContent value="links" className="p-4 space-y-6">
                {/* Research Links */}
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="font-medium text-gray-700 flex items-center gap-1">
                      <Search className="h-4 w-4" />
                      Research Links
                    </h4>
                    {editing && (
                      <Button variant="outline" size="sm" onClick={() => {}}>
                        <Plus className="h-4 w-4 mr-1" />
                        Add Link
                      </Button>
                    )}
                  </div>

                  {editing && (
                    <div className="space-y-3 mb-4 p-4 bg-gray-50 rounded-lg">
                      <div className="grid grid-cols-2 gap-3">
                        <Input value={newLink.url} onChange={e => setNewLink({ ...newLink, url: e.target.value })} placeholder="URL" type="url" />
                        <Input value={newLink.title} onChange={e => setNewLink({ ...newLink, title: e.target.value })} placeholder="Title" />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <Input value={newLink.description} onChange={e => setNewLink({ ...newLink, description: e.target.value })} placeholder="Description (optional)" />
                        <Input value={newLink.category} onChange={e => setNewLink({ ...newLink, category: e.target.value })} placeholder="Category (optional)" />
                      </div>
                      <Button size="sm" onClick={handleLinkAdd} disabled={!newLink.url || !newLink.title}>
                        <Plus className="h-4 w-4 mr-1" />
                        Add Link
                      </Button>
                    </div>
                  )}

                  <div className="space-y-2">
                    {(formData.research_links || []).length === 0 ? (
                      <p className="text-gray-500 text-sm text-center py-4">No research links added yet</p>
                    ) : (
                      (formData.research_links || []).map((link, index) => (
                        <div key={index} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                          <a href={link.url} target="_blank" rel="noopener noreferrer" className="flex-1 min-w-0">
                            <p className="font-medium text-gray-900 truncate">{link.title}</p>
                            {link.description && <p className="text-sm text-gray-500 truncate">{link.description}</p>}
                            <p className="text-xs text-gray-400 truncate mt-1">{link.url}</p>
                            {link.category && <Badge variant="secondary" className="mt-1 w-fit">{link.category}</Badge>}
                          </a>
                          {editing && (
                            <Button variant="ghost" size="icon" onClick={() => handleLinkRemove(index)} className="text-red-500 hover:text-red-700">
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>

                {/* Interview Resources */}
                <ArrayFieldEditor
                  label="Interview Resources"
                  icon={BookOpen}
                  field="interview_resources"
                  value={(formData.interview_resources || []).map(r => typeof r === 'string' ? r : JSON.stringify(r))}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('interview_resources')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., Glassdoor interview questions, LeetCode problems, System design resources"
                  isObjectArray={true}
                />

                {/* Salary Data */}
                <div>
                  <h4 className="font-medium text-gray-700 mb-3 flex items-center gap-1">
                    <DollarSign className="h-4 w-4" />
                    Salary Data
                  </h4>
                  {editing ? (
                    <Textarea
                      value={formData.salary_data ? JSON.stringify(formData.salary_data, null, 2) : ''}
                      onChange={e => {
                        try {
                          handleInputChange('salary_data', e.target.value ? JSON.parse(e.target.value) : undefined)
                        } catch {
                          // Invalid JSON, ignore
                        }
                      }}
                      rows={4}
                      placeholder='{"levels_fyi": {"L3": "$150k"}, "glassdoor": {"avg": "$140k"}}'
                      className="font-mono text-sm"
                    />
                  ) : (
                    formData.salary_data ? (
                      <pre className="bg-gray-100 p-3 rounded text-sm overflow-x-auto">{JSON.stringify(formData.salary_data, null, 2)}</pre>
                    ) : (
                      <p className="text-gray-500">No salary data recorded</p>
                    )
                  )}
                </div>
              </TabsContent>

              <TabsContent value="ai" className="p-4 space-y-6">
                {/* AI Summary */}
                <div>
                  <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-1">
                    <Sparkles className="h-4 w-4 text-purple-500" />
                    AI Summary
                  </h4>
                  {editing ? (
                    <Textarea
                      value={formData.ai_summary || ''}
                      onChange={e => handleInputChange('ai_summary', e.target.value)}
                      rows={4}
                      placeholder="AI-generated company summary..."
                    />
                  ) : (
                    research?.ai_summary ? (
                      <p className="text-gray-600 whitespace-pre-wrap">{research.ai_summary}</p>
                    ) : (
                      <p className="text-gray-500">No AI summary available. Generate one from the job analysis.</p>
                    )
                  )}
                </div>

                {/* Key Insights */}
                <ArrayFieldEditor
                  label="Key Insights"
                  icon={Lightbulb}
                  field="ai_key_insights"
                  value={editing ? (formData.ai_key_insights || []) : (research?.ai_key_insights || [])}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('ai_key_insights')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., Strong engineering culture, Rapid growth phase"
                />

                {/* Interview Tips */}
                <ArrayFieldEditor
                  label="Interview Tips"
                  icon={MessageSquare}
                  field="ai_interview_tips"
                  value={editing ? (formData.ai_interview_tips || []) : (research?.ai_interview_tips || [])}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('ai_interview_tips')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., Prepare system design examples, Know their tech stack"
                />

                {/* Questions to Ask */}
                <ArrayFieldEditor
                  label="Questions to Ask"
                  icon={MessageSquare}
                  field="ai_questions_to_ask"
                  value={editing ? (formData.ai_questions_to_ask || []) : (research?.ai_questions_to_ask || [])}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('ai_questions_to_ask')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., What's the team structure? How do you handle technical debt?"
                />

                {/* Red Flags */}
                <ArrayFieldEditor
                  label="Red Flags"
                  icon={AlertTriangle}
                  field="ai_red_flags"
                  value={editing ? (formData.ai_red_flags || []) : (research?.ai_red_flags || [])}
                  newValue={newValue}
                  setNewValue={setNewValue}
                  onAdd={() => handleArrayAdd('ai_red_flags')}
                  onRemove={handleArrayRemove}
                  editing={editing}
                  placeholder="e.g., High turnover, Unclear promotion path"
                  variant="destructive"
                />
              </TabsContent>
            </Tabs>
          </>
        )}
      </CardContent>
    </Card>
  )
}

// Helper component for array fields
interface ArrayFieldEditorProps {
  label: string
  icon: React.ElementType
  field: keyof CompanyResearchFormData
  value: string[]
  newValue: string
  setNewValue: (v: string) => void
  onAdd: () => void
  onRemove: (field: keyof CompanyResearchFormData, value: string) => void
  editing: boolean
  placeholder: string
  isObjectArray?: boolean
  variant?: 'default' | 'destructive'
}

function ArrayFieldEditor({
  label,
  icon: Icon,
  field,
  value,
  newValue,
  setNewValue,
  onAdd,
  onRemove,
  editing,
  placeholder,
  isObjectArray,
  variant = 'default',
}: ArrayFieldEditorProps) {
  const badgeVariant = variant === 'destructive' ? 'destructive' : 'secondary'

  return (
    <div>
      <h4 className="font-medium text-gray-700 mb-2 flex items-center gap-1">
        <Icon className="h-4 w-4" />
        {label}
      </h4>
      {editing && (
        <div className="flex gap-2 mb-3">
          <Input
            value={newValue}
            onChange={e => setNewValue(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), onAdd())}
            placeholder={placeholder}
            className="flex-1"
          />
          <Button size="sm" onClick={onAdd} disabled={!newValue.trim()}>
            <Plus className="h-4 w-4" />
          </Button>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {value.length === 0 && !editing && (
          <p className="text-gray-500 text-sm">None added</p>
        )}
        {value.map((item, index) => (
          <Badge key={index} variant={badgeVariant} className="flex items-center gap-1">
            {isObjectArray ? '📄' : item}
            {editing && (
              <button
                onClick={() => onRemove(field, item)}
                className="ml-1 hover:text-red-500"
                aria-label="Remove"
              >
                ×
              </button>
            )}
          </Badge>
        ))}
      </div>
    </div>
  )
}