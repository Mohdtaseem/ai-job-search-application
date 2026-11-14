import '@testing-library/jest-dom'
import { vi } from 'vitest'

// Mock localStorage
const localStorageMock = {
  getItem: vi.fn(),
  setItem: vi.fn(),
  removeItem: vi.fn(),
  clear: vi.fn(),
}
Object.defineProperty(window, 'localStorage', { value: localStorageMock })

// Mock URL.createObjectURL and revokeObjectURL
Object.defineProperty(URL, 'createObjectURL', { value: vi.fn(() => 'blob:mock-url') })
Object.defineProperty(URL, 'revokeObjectURL', { value: vi.fn() })

// Mock document.createElement for anchor tags - return real element but mock click/remove
const originalCreateElement = document.createElement.bind(document)
document.createElement = vi.fn((tagName: string) => {
  const element = originalCreateElement(tagName)
  if (tagName === 'a') {
    element.click = vi.fn()
    element.remove = vi.fn()
  }
  return element
})

// Mock window.open
window.open = vi.fn(() => ({} as Window))

// Mock toast
vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    loading: vi.fn(),
    dismiss: vi.fn(),
  },
}))