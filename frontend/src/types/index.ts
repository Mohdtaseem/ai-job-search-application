export interface User {
  id: string
  email: string
  full_name: string | null
  is_active: boolean
  is_verified: boolean
  created_at: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  full_name?: string
}

export interface Profile {
  id: string
  user_id: string
  name: string
  location: string | null
  languages: string[]
  cv_language: string
  employment_status: string | null
  linkedin_headline: string | null
  education: EducationEntry[]
  experience: ExperienceEntry[]
  technical_skills: string[]
  certifications: string[]
  publications: Publication[]
  awards: string[]
  behavioral_traits: BehavioralTrait[]
  strengths: string[]
  growth_areas: string[]
  ideal_environment: string[]
  passions: string[]
  target_sectors: TargetSector[]
  dealbreakers: string[]
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface EducationEntry {
  degree: string
  field: string
  institution: string
  year_start: number
  year_end: number
  thesis?: string
  topics: string[]
}

export interface ExperienceEntry {
  title: string
  company: string
  location: string
  start_date: string
  end_date: string
  responsibilities: string[]
  achievements: string[]
}

export interface Publication {
  title: string
  authors: string[]
  journal: string
  year: number
  url?: string
}

export interface BehavioralTrait {
  trait: string
  description: string
}

export interface TargetSector {
  sector: string
  example_companies: string[]
}

export interface ProfileCreate {
  name: string
  location?: string
  languages?: string[]
  cv_language?: string
  employment_status?: string
  linkedin_headline?: string
  education?: EducationEntry[]
  experience?: ExperienceEntry[]
  technical_skills?: string[]
  certifications?: string[]
  publications?: Publication[]
  awards?: string[]
  behavioral_traits?: BehavioralTrait[]
  strengths?: string[]
  growth_areas?: string[]
  ideal_environment?: string[]
  passions?: string[]
  target_sectors?: TargetSector[]
  dealbreakers?: string[]
}

export interface ProfileUpdate extends Partial<ProfileCreate> {
  is_active?: boolean
}

export interface Resume {
  id: string
  filename: string
  original_filename: string
  file_path: string
  file_size: number
  content_type: string
  extracted_text: string | null
  parsed_profile_data: Record<string, unknown> | null
  is_processed: boolean
  processing_error: string | null
  created_at: string
}

export interface Job {
  id: string
  url: string
  title: string
  company: string | null
  location: string | null
  portal: string | null
  job_type: string | null
  description: string | null
  raw_data?: Record<string, unknown>
  required_skills: string[]
  preferred_skills: string[]
  experience_years: number | null
  education_level: string | null
  languages_required: string[]
  remote_policy: string | null
  salary_range: string | null
  key_responsibilities: string[]
  culture_signals: string[]
  scraped_at: string
  created_at: string
  updated_at: string
}

export interface SavedJob {
  id: string
  user_id: string
  job_id: string
  notes: string | null
  tags: string[]
  is_viewed: boolean
  overall_score: number | null
  verdict: string | null
  technical_score: number | null
  experience_score: number | null
  behavioral_score: number | null
  career_score: number | null
  strengths: string[]
  gaps: string[]
  location_verdict: string | null
  language_gate: string | null
  language_note: string | null
  created_at: string
  updated_at: string
  job?: Job
}

export interface Application {
  id: string
  user_id: string
  job_id: string
  cover_letter_text: string | null
  notes: string | null
  status: ApplicationStatus
  applied_at: string
  submitted_at: string | null
  interview_date: string | null
  created_at: string
  updated_at: string
  job?: Job
}

export type ApplicationStatus =
  | 'draft'
  | 'ready_to_send'
  | 'submitted'
  | 'interview'
  | 'offer'
  | 'rejected'
  | 'withdrawn'

export interface GeneratedDocument {
  id: string
  user_id: string
  document_type: string
  file_path: string
  latex_source_path: string | null
  content_json: Record<string, unknown>
  application_id: string | null
  created_at: string
}

// Auto-Apply Types
export type AutoApplyStatus =
  | 'pending'
  | 'eligibility_check'
  | 'eligible'
  | 'documents_generating'
  | 'documents_ready'
  | 'prepared'
  | 'awaiting_user_review'
  | 'ready_to_submit'
  | 'submitting'
  | 'submitted'
  | 'manual_action_required'
  | 'failed'
  | 'skipped'

export type SubmissionProviderType =
  | 'manual'
  | 'linkedin_easy_apply'
  | 'indeed_quick_apply'
  | 'company_portal'
  | 'email'
  | 'greenhouse'
  | 'lever'
  | 'ashby'
  | 'workday'
  | 'icims'
  | 'smartrecruiters'
  | 'unknown'

export interface AutoApplySettings {
  id: string
  user_id: string
  auto_apply_enabled: boolean
  min_overall_score: number
  min_technical_score: number
  min_experience_score: number
  require_location_match: boolean
  require_employment_type_match: boolean
  require_visa_sponsorship: boolean
  excluded_keywords: string[]
  excluded_companies: string[]
  excluded_portals: string[]
  auto_generate_cv: boolean
  auto_generate_cover_letter: boolean
  auto_generate_interview_prep: boolean
  max_applications_per_day: number
  max_applications_per_week: number
  require_manual_review_for_unsupported_portals: boolean
  skip_jobs_with_captcha: boolean
  skip_jobs_with_legal_declarations: boolean
  skip_jobs_missing_mandatory_fields: boolean
  created_at: string
  updated_at: string
}

export interface AutoApplySettingsUpdate {
  auto_apply_enabled?: boolean
  min_overall_score?: number
  min_technical_score?: number
  min_experience_score?: number
  require_location_match?: boolean
  require_employment_type_match?: boolean
  require_visa_sponsorship?: boolean
  excluded_keywords?: string[]
  excluded_companies?: string[]
  excluded_portals?: string[]
  auto_generate_cv?: boolean
  auto_generate_cover_letter?: boolean
  auto_generate_interview_prep?: boolean
  max_applications_per_day?: number
  max_applications_per_week?: number
  require_manual_review_for_unsupported_portals?: boolean
  skip_jobs_with_captcha?: boolean
  skip_jobs_with_legal_declarations?: boolean
  skip_jobs_missing_mandatory_fields?: boolean
}

export interface AutoApplyLog {
  id: string
  user_id: string
  job_id: string
  application_id: string | null
  status: AutoApplyStatus
  previous_status: AutoApplyStatus | null
  eligibility_passed: boolean | null
  eligibility_reasons: string[]
  eligibility_details: Record<string, unknown>
  job_score: number | null
  min_score_threshold: number | null
  portal_provider: SubmissionProviderType | null
  portal_url: string | null
  portal_application_id: string | null
  submission_response: Record<string, unknown> | null
  cv_document_id: string | null
  cover_letter_document_id: string | null
  error_message: string | null
  error_stage: string | null
  retry_count: number
  max_retries: number
  started_at: string
  completed_at: string | null
  created_at: string
  updated_at: string
  job?: {
    title: string
    company: string | null
    location: string | null
    portal: string | null
  }
}

export interface AutoApplyStats {
  by_status: Record<string, number>
  daily_count: number
  weekly_count: number
  monthly_count: number
  total_processed: number
  successful_submissions: number
  success_rate: number
}

export interface PreparedApplication {
  log_id: string
  job_title: string
  company: string | null
  job_url: string | null
  portal_provider: string | null
  portal_url: string | null
  portal_application_id: string | null
  submission_response: Record<string, unknown> | null
  cv_document_id: string | null
  cover_letter_document_id: string | null
  status: AutoApplyStatus
  eligibility_passed: boolean | null
  eligibility_reasons: string[]
  eligibility_details: Record<string, unknown>
  job_score: number | null
  min_score_threshold: number | null
  created_at: string
}

// Job Source Types
export type JobSourceType = 'rss' | 'api' | 'search'

export interface JobSource {
  id: string
  user_id: string
  name: string
  source_type: JobSourceType
  url: string
  headers: Record<string, string>
  params: Record<string, string>
  search_query: string | null
  max_results: number
  is_active: boolean
  last_checked: string | null
  created_at: string
  updated_at: string
}

export interface JobSourceCreate {
  name: string
  source_type: JobSourceType
  url: string
  headers?: Record<string, string>
  params?: Record<string, string>
  search_query?: string
  max_results?: number
  is_active?: boolean
}

export interface JobSourceUpdate {
  name?: string
  url?: string
  headers?: Record<string, string>
  params?: Record<string, string>
  search_query?: string
  max_results?: number
  is_active?: boolean
}

export interface KanbanFilters {
  search: string
  dateFrom: string
  dateTo: string
  minScore: string
  company: string
  statuses: string[]
}

// ============================================================================
// Enhanced Application Types (Phase 11B.3)
// ============================================================================

// Company Research
export type ContactType =
  | 'hiring_manager'
  | 'recruiter'
  | 'referral'
  | 'interviewer'
  | 'hr'
  | 'other'

export type ReminderType =
  | 'follow_up'
  | 'interview_prep'
  | 'thank_you'
  | 'check_status'
  | 'deadline'
  | 'custom'

export type ReminderStatus =
  | 'pending'
  | 'completed'
  | 'snoozed'
  | 'dismissed'

export type ChecklistCategory =
  | 'documents'
  | 'preparation'
  | 'submission'
  | 'follow_up'
  | 'interview'
  | 'offer'
  | 'custom'

export type HistoryActionType =
  | 'status_change'
  | 'note_added'
  | 'note_updated'
  | 'document_generated'
  | 'document_submitted'
  | 'interview_scheduled'
  | 'contact_added'
  | 'contact_updated'
  | 'reminder_created'
  | 'reminder_completed'
  | 'checklist_item_toggled'
  | 'research_updated'
  | 'custom'

export interface ResearchLink {
  url: string
  title: string
  description?: string
  category?: string
}

export interface CompanyResearch {
  id: string
  user_id: string
  application_id: string
  job_id: string
  company_name: string
  company_website?: string
  company_size?: string
  company_industry?: string
  company_description?: string
  company_mission?: string
  company_values: string[]
  company_news: Record<string, unknown>[]
  company_culture_notes?: string
  company_tech_stack: string[]
  company_competitors: string[]
  company_social_links: Record<string, string>
  research_links: ResearchLink[]
  interview_resources: Record<string, unknown>[]
  salary_data?: Record<string, unknown>
  ai_summary?: string
  ai_key_insights: string[]
  ai_interview_tips: string[]
  ai_questions_to_ask: string[]
  ai_red_flags: string[]
  last_researched_at?: string
  research_version: number
  created_at: string
  updated_at: string
}

export interface CompanyResearchCreate {
  company_name: string
  company_website?: string
  company_size?: string
  company_industry?: string
  company_description?: string
  company_mission?: string
  company_values?: string[]
  company_news?: Record<string, unknown>[]
  company_culture_notes?: string
  company_tech_stack?: string[]
  company_competitors?: string[]
  company_social_links?: Record<string, string>
  research_links?: ResearchLink[]
  interview_resources?: Record<string, unknown>[]
  salary_data?: Record<string, unknown>
}

export interface CompanyResearchUpdate extends Partial<CompanyResearchCreate> {
  ai_summary?: string
  ai_key_insights?: string[]
  ai_interview_tips?: string[]
  ai_questions_to_ask?: string[]
  ai_red_flags?: string[]
}

// Contacts
export interface Contact {
  id: string
  user_id: string
  application_id: string
  name: string
  email?: string
  phone?: string
  linkedin_url?: string
  title?: string
  department?: string
  contact_type: ContactType
  is_primary: boolean
  last_contacted_at?: string
  next_contact_at?: string
  contact_frequency_days?: number
  notes?: string
  how_met?: string
  interaction_history: InteractionHistoryEntry[]
  created_at: string
  updated_at: string
}

export interface InteractionHistoryEntry {
  date: string
  type: string
  notes?: string
  outcome?: string
}

export interface ContactCreate {
  name: string
  email?: string
  phone?: string
  linkedin_url?: string
  title?: string
  department?: string
  contact_type?: ContactType
  is_primary?: boolean
  notes?: string
  how_met?: string
  contact_frequency_days?: number
}

export interface ContactUpdate extends Partial<ContactCreate> {
  next_contact_at?: string
  interaction_history?: InteractionHistoryEntry[]
}

// Reminders
export interface ApplicationReminder {
  id: string
  user_id: string
  application_id: string
  contact_id?: string
  title: string
  description?: string
  reminder_type: ReminderType
  status: ReminderStatus
  due_date: string
  reminder_date?: string
  completed_at?: string
  snoozed_until?: string
  is_recurring: boolean
  recurrence_rule?: string
  priority: number
  created_at: string
  updated_at: string
}

export interface ReminderCreate {
  title: string
  description?: string
  reminder_type?: ReminderType
  due_date: string
  reminder_date?: string
  contact_id?: string
  is_recurring?: boolean
  recurrence_rule?: string
  priority?: number
}

export interface ReminderUpdate {
  title?: string
  description?: string
  reminder_type?: ReminderType
  status?: ReminderStatus
  due_date?: string
  reminder_date?: string
  contact_id?: string
  is_recurring?: boolean
  recurrence_rule?: string
  priority?: number
  snoozed_until?: string
}

// Checklist
export interface ApplicationChecklist {
  id: string
  user_id: string
  application_id: string
  title: string
  description?: string
  category: ChecklistCategory
  is_completed: boolean
  completed_at?: string
  completed_by?: string
  is_required: boolean
  due_date?: string
  document_id?: string
  external_url?: string
  sort_order: number
  created_at: string
  updated_at: string
}

export interface ChecklistItemCreate {
  title: string
  description?: string
  category?: ChecklistCategory
  is_required?: boolean
  due_date?: string
  document_id?: string
  external_url?: string
  sort_order?: number
}

export interface ChecklistItemUpdate extends Partial<ChecklistItemCreate> {
  is_completed?: boolean
}

// History
export interface ApplicationHistory {
  id: string
  user_id: string
  application_id: string
  action_type: HistoryActionType
  action_label: string
  field_name?: string
  old_value?: string
  new_value?: string
  description?: string
  metadata: Record<string, unknown>
  created_at: string
}

// Enhanced Application Detail (combined response)
export interface EnhancedApplicationDetail {
  application_id: string
  company_research?: CompanyResearch
  contacts: Contact[]
  reminders: ApplicationReminder[]
  checklist: ApplicationChecklist[]
  history: ApplicationHistory[]
}
