import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// Hoisted mock for axios
const mockAxiosInstance = vi.hoisted(() => {
  const calls: any[] = []
  const instance = vi.fn((config: any) => {
    calls.push(config)
    return Promise.resolve({ status: 200, data: {} })
  })
  instance.interceptors = {
    request: { use: vi.fn() },
    response: { use: vi.fn() },
  }
  instance.post = vi.fn()
  instance.get = vi.fn()
  instance.__calls = calls
  return instance
})

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => mockAxiosInstance),
  },
}))

// We'll dynamically import the real api module in each test
let apiModule: any
let responseInterceptor: (response: any) => any
let responseInterceptorError: (error: any) => Promise<any>

async function loadApiModule() {
  vi.resetModules()
  apiModule = await import('./api')

  // Capture interceptors from the mocked axios instance
  const calls = mockAxiosInstance.interceptors.response.use.mock.calls
  if (calls.length > 0) {
    responseInterceptor = calls[calls.length - 1][0]
    responseInterceptorError = calls[calls.length - 1][1]
  }

  // Register the auth failure handler (simulating what authStore does)
  apiModule.setAuthFailureHandler(() => {
    // Handler called - we'll track this via a mock
  })
}

describe('Auth Interceptor', () => {
  let authFailureHandler: ReturnType<typeof vi.fn>

  beforeEach(async () => {
    vi.clearAllMocks()
    authFailureHandler = vi.fn()

    // Reset call tracking
    mockAxiosInstance.__calls.length = 0

    // Set up default mock behaviors
    mockAxiosInstance.post.mockResolvedValue({ status: 200 })
    mockAxiosInstance.mockResolvedValue({ status: 200, data: {} })

    await loadApiModule()

    // Override the auth failure handler with our mock
    apiModule.setAuthFailureHandler(authFailureHandler)
  })

  afterEach(() => {
    vi.resetModules()
  })

  it('should register response interceptor', () => {
    expect(mockAxiosInstance.interceptors.response.use).toHaveBeenCalled()
    expect(responseInterceptor).toBeDefined()
    expect(responseInterceptorError).toBeDefined()
  })

  it('should pass through successful responses', async () => {
    const response = { data: { success: true }, status: 200 }
    const result = await responseInterceptor!(response)
    expect(result).toBe(response)
  })

  it('should exclude /auth/refresh from retry logic', async () => {
    const error = {
      config: { url: '/auth/refresh', _retry: false },
      response: { status: 401 },
    }

    const result = responseInterceptorError!(error)
    await expect(result).rejects.toBe(error)
    expect(mockAxiosInstance.post).not.toHaveBeenCalled()
  })

  it('should not retry requests that already have _retry flag', async () => {
    const error = {
      config: { url: '/api/v1/some-endpoint', _retry: true },
      response: { status: 401 },
    }

    const result = responseInterceptorError!(error)
    await expect(result).rejects.toBe(error)
    expect(mockAxiosInstance.post).not.toHaveBeenCalled()
  })

  it('should set _retry flag on original request', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false }
    const error = {
      config: originalRequest,
      response: { status: 401 },
    }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    mockAxiosInstance.mockResolvedValueOnce({ status: 200, data: {} })

    const result = responseInterceptorError!(error)
    await expect(result).resolves.toBeDefined()

    expect(originalRequest._retry).toBe(true)
  })

  it('should deduplicate concurrent 401 requests with shared refresh promise', async () => {
    const error1 = { config: { url: '/api/v1/endpoint1', _retry: false }, response: { status: 401 } }
    const error2 = { config: { url: '/api/v1/endpoint2', _retry: false }, response: { status: 401 } }
    const error3 = { config: { url: '/api/v1/endpoint3', _retry: false }, response: { status: 401 } }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    mockAxiosInstance.mockResolvedValue({ status: 200, data: {} })

    const [result1, result2, result3] = await Promise.all([
      responseInterceptorError!(error1),
      responseInterceptorError!(error2),
      responseInterceptorError!(error3),
    ])

    // Refresh should only be called ONCE
    expect(mockAxiosInstance.post).toHaveBeenCalledTimes(1)
    expect(mockAxiosInstance.post).toHaveBeenCalledWith('/auth/refresh')

    // All original requests should be retried (3 times)
    expect(mockAxiosInstance.mock.calls).toHaveLength(3)
  })

  it('should retry original request after successful refresh', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false, headers: {} }
    const error = { config: originalRequest, response: { status: 401 } }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    const retryResponse = { status: 200, data: { success: true } }
    mockAxiosInstance.mockResolvedValueOnce(retryResponse)

    const result = await responseInterceptorError!(error)

    expect(result).toEqual(retryResponse)
    expect(mockAxiosInstance.post).toHaveBeenCalledWith('/auth/refresh')
  })

  it('should call auth failure handler on refresh 401', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false }
    const error = { config: originalRequest, response: { status: 401 } }

    const refreshError = new Error('Unauthorized')
    ;(refreshError as any).response = { status: 401 }

    mockAxiosInstance.post.mockRejectedValueOnce(refreshError)

    await expect(responseInterceptorError!(error)).rejects.toThrow()

    expect(authFailureHandler).toHaveBeenCalled()
  })

  it('should not call auth failure handler on refresh 500', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false }
    const error = { config: originalRequest, response: { status: 401 } }

    const refreshError = new Error('Internal Server Error')
    ;(refreshError as any).response = { status: 500 }

    mockAxiosInstance.post.mockRejectedValueOnce(refreshError)

    await expect(responseInterceptorError!(error)).rejects.toThrow()

    expect(authFailureHandler).not.toHaveBeenCalled()
  })

  it('should reject original request on refresh 500 without redirect', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false }
    const error = { config: originalRequest, response: { status: 401 } }

    const refreshError = new Error('Internal Server Error')
    ;(refreshError as any).response = { status: 500 }

    mockAxiosInstance.post.mockRejectedValueOnce(refreshError)

    const result = responseInterceptorError!(error)
    await expect(result).rejects.toBe(error)
  })

  it('should clear refresh promise after successful completion', async () => {
    const error1 = { config: { url: '/api/v1/endpoint1', _retry: false }, response: { status: 401 } }
    const error2 = { config: { url: '/api/v1/endpoint2', _retry: false }, response: { status: 401 } }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    mockAxiosInstance.mockResolvedValue({ status: 200, data: {} })

    await Promise.all([responseInterceptorError!(error1), responseInterceptorError!(error2)])

    const error3 = { config: { url: '/api/v1/endpoint3', _retry: false }, response: { status: 401 } }
    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    mockAxiosInstance.mockResolvedValueOnce({ status: 200, data: {} })

    await responseInterceptorError!(error3)

    expect(mockAxiosInstance.post).toHaveBeenCalledTimes(2)
  })

  it('should clear refresh promise after failure', async () => {
    const error1 = { config: { url: '/api/v1/endpoint1', _retry: false }, response: { status: 401 } }
    const error2 = { config: { url: '/api/v1/endpoint2', _retry: false }, response: { status: 401 } }

    const refreshError = new Error('Internal Server Error')
    ;(refreshError as any).response = { status: 500 }

    mockAxiosInstance.post.mockRejectedValueOnce(refreshError)

    await Promise.allSettled([responseInterceptorError!(error1), responseInterceptorError!(error2)])

    const error3 = { config: { url: '/api/v1/endpoint3', _retry: false }, response: { status: 401 } }
    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    mockAxiosInstance.mockResolvedValueOnce({ status: 200, data: {} })

    await responseInterceptorError!(error3)

    expect(mockAxiosInstance.post).toHaveBeenCalledTimes(2)
  })

  it('should not create infinite loop on repeated 200 refresh responses', async () => {
    const originalRequest = { url: '/api/v1/test', _retry: false, headers: {} }
    const error = { config: originalRequest, response: { status: 401 } }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    // First retry still returns 401 (simulating backend issue)
    const retryError = new Error('Unauthorized')
    ;(retryError as any).config = { ...originalRequest, _retry: true }
    ;(retryError as any).response = { status: 401 }
    mockAxiosInstance.mockRejectedValueOnce(retryError)

    const result = responseInterceptorError!(error)
    await expect(result).rejects.toBeDefined()

    expect(mockAxiosInstance.post).toHaveBeenCalledTimes(1)
    // Original request should only be retried once
    expect(mockAxiosInstance.mock.calls.filter(([config]) => config.url === '/api/v1/test')).toHaveLength(1)
  })

  it('each original request retries at most once', async () => {
    const error = { config: { url: '/api/v1/test', _retry: false }, response: { status: 401 } }

    mockAxiosInstance.post.mockResolvedValueOnce({ status: 200 })
    // First retry returns 401 again
    const retryError = new Error('Unauthorized')
    ;(retryError as any).config = { url: '/api/v1/test', _retry: true }
    ;(retryError as any).response = { status: 401 }
    mockAxiosInstance.mockRejectedValueOnce(retryError)

    await expect(responseInterceptorError!(error)).rejects.toBeDefined()

    expect(mockAxiosInstance.post).toHaveBeenCalledTimes(1)
    // Retry attempted once
    expect(mockAxiosInstance.mock.calls.filter(([config]) => config.url === '/api/v1/test')).toHaveLength(1)
  })
})
