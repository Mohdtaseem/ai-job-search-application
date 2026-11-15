import axios from 'axios'

export const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true, // Send cookies with requests
})

// Request interceptor - no longer needed for auth (cookies sent automatically)
// but keep for other custom headers if needed
api.interceptors.request.use(
  (config) => config,
  (error) => Promise.reject(error)
)

// Auth failure handler - set by auth store to avoid circular imports
let onAuthFailure: (() => void) | null = null

export const setAuthFailureHandler = (handler: (() => void) | null) => {
  onAuthFailure = handler
}

// Refresh promise singleton for deduplicating concurrent refresh attempts
let refreshPromise: Promise<void> | null = null

// Response interceptor for token refresh using cookies
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    const publicAuthPaths = [
      '/auth/login',
      '/auth/register',
      '/auth/logout',
      '/auth/refresh',
      '/auth/password-reset/request',
      '/auth/password-reset/confirm',
    ]
    const isPublicAuthRequest = publicAuthPaths.some((path) => originalRequest?.url?.includes(path))

    // Only retry on 401 from original request, and only once
    if (error.response?.status === 401 && !isPublicAuthRequest && originalRequest && !originalRequest._retry) {
      // Never attempt refresh for the refresh endpoint itself
      if (originalRequest.url?.includes('/auth/refresh')) {
        return Promise.reject(error)
      }

      originalRequest._retry = true

      // Create or reuse shared refresh promise
      if (!refreshPromise) {
        refreshPromise = (async () => {
          try {
            await api.post('/auth/refresh')
          } catch (refreshError: any) {
            // If refresh fails with 401, trigger logout via handler
            if (refreshError.response?.status === 401) {
              onAuthFailure?.()
            }
            // Re-throw to reject all waiting requests
            throw refreshError
          } finally {
            // Always clear the singleton after completion or failure
            refreshPromise = null
          }
        })()
      }

      try {
        // Wait for shared refresh to complete
        await refreshPromise
        // Retry original request with new access token (via cookie)
        return api(originalRequest)
      } catch {
        // Refresh failed - reject original request
        return Promise.reject(error)
      }
    }

    return Promise.reject(error)
  }
)

// Background task polling
export interface TaskResult {
  status: 'queued' | 'started' | 'finished' | 'failed'
  result?: any
  error?: string
}

export async function pollTaskStatus(
  jobId: string,
  onProgress?: (status: string, result?: any) => void,
  interval: number = 2000,
  timeout: number = 300000
): Promise<TaskResult> {
  const startTime = Date.now()

  return new Promise((resolve, reject) => {
    const poll = async () => {
      try {
        if (Date.now() - startTime > timeout) {
          reject(new Error('Task polling timeout'))
          return
        }

        const response = await api.get(`/tasks/${jobId}`)
        const result = response.data as TaskResult

        if (onProgress) {
          onProgress(result.status, result.result)
        }

        if (result.status === 'finished') {
          resolve(result)
        } else if (result.status === 'failed') {
          reject(new Error(result.error || 'Task failed'))
        } else {
          // Still queued or started, continue polling
          setTimeout(poll, interval)
        }
      } catch (error) {
        reject(error)
      }
    }

    poll()
  })
}

// Helper to enqueue a task and wait for result
export async function enqueueAndWait(
  enqueueFn: () => Promise<{ job_id: string }>,
  onProgress?: (status: string, result?: any) => void
): Promise<any> {
  const { job_id } = await enqueueFn()
  const result = await pollTaskStatus(job_id, onProgress)
  return result.result
}

// Job Sources API
export interface JobSource {
  id: string
  user_id: string
  name: string
  source_type: 'rss' | 'api' | 'search'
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
  source_type: 'rss' | 'api' | 'search'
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

export interface DiscoveryResult {
  status: string
  jobs_discovered: number
  jobs_saved: number
  errors?: string[]
}

export const jobSourcesApi = {
  list: () => api.get<JobSource[]>('/job-sources'),
  get: (id: string) => api.get<JobSource>(`/job-sources/${id}`),
  create: (data: JobSourceCreate) => api.post<JobSource>('/job-sources', data),
  update: (id: string, data: JobSourceUpdate) => api.patch<JobSource>(`/job-sources/${id}`, data),
  delete: (id: string) => api.delete(`/job-sources/${id}`),
  discover: (id: string) => api.post<DiscoveryResult>(`/job-sources/${id}/discover`),
  discoverAll: () => api.post<DiscoveryResult>('/job-sources/discover-all'),
  discoverAllBackground: () => api.post<{ status: string; job_id: string }>('/job-sources/discover-all/background'),
  discoverForProfile: () => api.post<{ status: string; job_id: string; source_created: boolean; sources: string[] }>('/job-sources/discover-for-profile'),
}

// ============================================================================
// Auto-Apply API (Phase 12)
// ============================================================================

import type {
  AutoApplySettings,
  AutoApplySettingsUpdate,
  AutoApplyLog,
  AutoApplyStats,
} from '../types'

export const autoApplyApi = {
  getSettings: () => api.get<AutoApplySettings>('/auto-apply/settings'),
  updateSettings: (data: AutoApplySettingsUpdate) =>
    api.patch<AutoApplySettings>('/auto-apply/settings', data),
  getLogs: (params?: { limit?: number; offset?: number; status?: string }) =>
    api.get<AutoApplyLog[]>('/auto-apply/logs', { params }),
  getStats: () => api.get<AutoApplyStats>('/auto-apply/stats'),
  getPrepared: () => api.get<any[]>('/auto-apply/prepared'),
  confirmSubmit: (logId: string) =>
    api.post(`/auto-apply/logs/${logId}/confirm-submit`),
  retry: (logId: string) =>
    api.post(`/auto-apply/logs/${logId}/retry`),
  processJob: (jobId: string) =>
    api.post('/auto-apply/process-job', { job_id: jobId }),
  processJobs: (jobIds: string[]) =>
    api.post('/auto-apply/process-jobs', { job_ids: jobIds }),
  getLogForApplication: (applicationId: string) =>
    api.get<AutoApplyLog>(`/auto-apply/application/${applicationId}`),
}

// ============================================================================
// Enhanced Applications API (Phase 11B.3)
// ============================================================================

import type {
  CompanyResearch,
  CompanyResearchCreate,
  CompanyResearchUpdate,
  Contact,
  ContactCreate,
  ContactUpdate,
  ApplicationReminder,
  ReminderCreate,
  ReminderUpdate,
  ApplicationChecklist,
  ChecklistItemCreate,
  ChecklistItemUpdate,
  ApplicationHistory,
  EnhancedApplicationDetail,
} from '../types'

export const enhancedApplicationsApi = {
  // Company Research
  getResearch: (applicationId: string) =>
    api.get<CompanyResearch>(`/jobs/applications/${applicationId}/research`),
  createResearch: (applicationId: string, data: CompanyResearchCreate) =>
    api.post<CompanyResearch>(`/jobs/applications/${applicationId}/research`, data),
  updateResearch: (applicationId: string, data: CompanyResearchUpdate) =>
    api.patch<CompanyResearch>(`/jobs/applications/${applicationId}/research`, data),
  deleteResearch: (applicationId: string) =>
    api.delete(`/jobs/applications/${applicationId}/research`),

  // Contacts
  listContacts: (applicationId: string) =>
    api.get<Contact[]>(`/jobs/applications/${applicationId}/contacts`),
  createContact: (applicationId: string, data: ContactCreate) =>
    api.post<Contact>(`/jobs/applications/${applicationId}/contacts`, data),
  updateContact: (applicationId: string, contactId: string, data: ContactUpdate) =>
    api.patch<Contact>(`/jobs/applications/${applicationId}/contacts/${contactId}`, data),
  deleteContact: (applicationId: string, contactId: string) =>
    api.delete(`/jobs/applications/${applicationId}/contacts/${contactId}`),

  // Reminders
  listReminders: (applicationId: string, status?: string) =>
    api.get<ApplicationReminder[]>(`/jobs/applications/${applicationId}/reminders`, { params: { status } }),
  createReminder: (applicationId: string, data: ReminderCreate) =>
    api.post<ApplicationReminder>(`/jobs/applications/${applicationId}/reminders`, data),
  updateReminder: (applicationId: string, reminderId: string, data: ReminderUpdate) =>
    api.patch<ApplicationReminder>(`/jobs/applications/${applicationId}/reminders/${reminderId}`, data),
  snoozeReminder: (applicationId: string, reminderId: string, snoozeUntil: string) =>
    api.post<ApplicationReminder>(`/jobs/applications/${applicationId}/reminders/${reminderId}/snooze`, { snooze_until: snoozeUntil }),
  deleteReminder: (applicationId: string, reminderId: string) =>
    api.delete(`/jobs/applications/${applicationId}/reminders/${reminderId}`),

  // Checklist
  listChecklist: (applicationId: string, category?: string) =>
    api.get<ApplicationChecklist[]>(`/jobs/applications/${applicationId}/checklist`, { params: { category } }),
  createChecklistItem: (applicationId: string, data: ChecklistItemCreate) =>
    api.post<ApplicationChecklist>(`/jobs/applications/${applicationId}/checklist`, data),
  updateChecklistItem: (applicationId: string, itemId: string, data: ChecklistItemUpdate) =>
    api.patch<ApplicationChecklist>(`/jobs/applications/${applicationId}/checklist/${itemId}`, data),
  deleteChecklistItem: (applicationId: string, itemId: string) =>
    api.delete(`/jobs/applications/${applicationId}/checklist/${itemId}`),
  reorderChecklist: (applicationId: string, itemIds: string[]) =>
    api.post<ApplicationChecklist[]>(`/jobs/applications/${applicationId}/checklist/reorder`, { item_ids: itemIds }),

  // History
  getHistory: (applicationId: string, params?: { limit?: number; offset?: number; action_type?: string }) =>
    api.get<ApplicationHistory[]>(`/jobs/applications/${applicationId}/history`, { params }),

  // Enhanced Detail (all in one)
  getEnhancedDetail: (applicationId: string) =>
    api.get<EnhancedApplicationDetail>(`/jobs/applications/${applicationId}/enhanced`),
}
