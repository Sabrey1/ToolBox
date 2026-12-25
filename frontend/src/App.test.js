import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App.vue'
import { AUTH_TOKEN_STORAGE_KEY } from './composables/useAuth'

const USER = {
  id: 7,
  name: 'Ada Lovelace',
  email: 'ada@example.com',
  avatar_url: null,
  provider: 'google',
  role: 'user',
  created_at: '2026-12-25T10:00:00',
}

const AUTO_LABEL = 'Auto-detect (all 17 languages)'
const LANGUAGES_PAYLOAD = {
  auto: AUTO_LABEL,
  languages: [
    { code: 'khm+eng', label: 'Khmer + English' },
    { code: 'eng', label: 'English' },
    { code: 'khm', label: 'Khmer' },
  ],
}

const OCR_RESULT = {
  text: 'Guest extracted text',
  language: 'khm+eng',
  language_label: 'Khmer + English',
  auto_detected: false,
  processing_ms: 321,
  image: { width: 800, height: 400 },
}

const originalCreateObjectURL = URL.createObjectURL
const originalRevokeObjectURL = URL.revokeObjectURL

function jsonResponse(body, { ok = true, status = 200 } = {}) {
  return { ok, status, json: vi.fn().mockResolvedValue(body) }
}

function installFetch(handler = () => undefined) {
  const fetchMock = vi.fn().mockImplementation((url, options = {}) => {
    const custom = handler(url, options)
    if (custom !== undefined) {
      return Promise.resolve(custom)
    }
    if (url === '/api/tools/image-to-text/languages') {
      return Promise.resolve(jsonResponse(LANGUAGES_PAYLOAD))
    }
    return Promise.reject(new Error(`Unexpected request: ${url}`))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function mountApp() {
  const wrapper = mount(App)
  await flushPromises()
  return wrapper
}

function makeFile(name = 'receipt.png', type = 'image/png') {
  return new File(['fake image bytes'], name, { type })
}

beforeEach(() => {
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'test-client-id.apps.googleusercontent.com')
  localStorage.clear()
  delete window.google
  URL.createObjectURL = vi.fn(() => 'blob:test-preview')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  delete window.google
  localStorage.clear()
  URL.createObjectURL = originalCreateObjectURL
  URL.revokeObjectURL = originalRevokeObjectURL
  document.body.innerHTML = ''
})

describe('App home and tools flow', () => {
  it('opens on the home page with feature cards and a logo-only guest header', async () => {
    const fetchMock = installFetch()
    const wrapper = await mountApp()

    expect(wrapper.find('.app-header').exists()).toBe(true)
    expect(wrapper.find('.home-view').exists()).toBe(true)
    expect(wrapper.find('#home-heading').text()).toBe(
      'Every tool you need for images and PDFs in one place.',
    )

    const cards = wrapper.findAll('.feature-card')
    expect(cards).toHaveLength(2)
    expect(cards[0].text()).toContain('Image to Text')
    expect(cards[1].text()).toContain('PDF to Word')
    expect(cards[0].text()).not.toContain('Works without login')
    expect(cards[1].text()).not.toContain('Works without login')
    expect(wrapper.findAll('.feature-card__meta')).toHaveLength(0)
    expect(wrapper.findAll('.benefit-card')).toHaveLength(3)
    expect(wrapper.find('#ocr-heading').exists()).toBe(false)

    expect(wrapper.find('.app-nav').exists()).toBe(false)
    expect(wrapper.findAll('.nav-tab')).toHaveLength(0)
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
    expect(wrapper.find('.auth-overlay').exists()).toBe(false)
    expect(wrapper.find('.app-account').text()).toBe('')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('opens tools from their feature cards and returns home with the logo', async () => {
    const fetchMock = installFetch()
    const wrapper = await mountApp()

    await wrapper.find('.feature-card[data-tool="pdf-to-word"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('#pdf-heading').text()).toBe('Convert PDFs into editable Word files.')
    expect(wrapper.find('.home-view').exists()).toBe(false)
    expect(wrapper.find('.login-button').exists()).toBe(false)

    await wrapper.find('.app-brand').trigger('click')
    await flushPromises()
    expect(wrapper.find('.home-view').exists()).toBe(true)

    await wrapper.find('.feature-card[data-tool="image-to-text"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('#ocr-heading').text()).toBe('Turn images into editable text.')
    expect(wrapper.find('.login-button').exists()).toBe(false)
    const languagesCall = fetchMock.mock.calls.find(
      ([url]) => url === '/api/tools/image-to-text/languages',
    )
    expect(languagesCall[1].headers).toEqual({ Accept: 'application/json' })
  })

  it('lets a guest extract text from an image without any login controls', async () => {
    const fetchMock = installFetch((url, options) => {
      if (url === '/api/tools/image-to-text' && options.method === 'POST') {
        return jsonResponse(OCR_RESULT)
      }
      return undefined
    })
    const wrapper = await mountApp()

    await wrapper.find('.feature-card[data-tool="image-to-text"]').trigger('click')
    await flushPromises()

    const file = makeFile()
    const input = wrapper.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', {
      value: [file],
      configurable: true,
    })

    await input.trigger('change')
    await flushPromises()
    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    const ocrCall = fetchMock.mock.calls.find(
      ([url, options]) => url === '/api/tools/image-to-text' && options.method === 'POST',
    )
    expect(ocrCall[1].headers).toEqual({ Accept: 'application/json' })
    expect(ocrCall[1].body).toBeInstanceOf(FormData)
    expect(ocrCall[1].body.get('file').name).toBe('receipt.png')
    expect(wrapper.find('.ocr-result-text').element.value).toBe('Guest extracted text')
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
  })

  it('restores a saved session, shows the account, and signs out without login buttons', async () => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'stored-token')
    const fetchMock = installFetch((url) => {
      if (url === '/api/auth/me') {
        return jsonResponse(USER)
      }
      return undefined
    })
    const wrapper = mount(App)

    expect(wrapper.find('.app-header').exists()).toBe(true)
    expect(wrapper.find('.home-view').exists()).toBe(true)
    expect(wrapper.find('.session-loader').exists()).toBe(false)

    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer stored-token',
      },
    })
    expect(wrapper.find('.account-name').text()).toBe('Ada Lovelace')
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
    expect(wrapper.find('.home-view').exists()).toBe(true)

    await wrapper.find('.signout-button').trigger('click')
    await flushPromises()

    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
    expect(wrapper.find('.account-name').exists()).toBe(false)
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
    expect(wrapper.find('.app-account').text()).toBe('')
    expect(wrapper.find('.home-view').exists()).toBe(true)
  })

  it('keeps the home page available when a saved session is rejected', async () => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'expired-token')
    installFetch((url) => {
      if (url === '/api/auth/me') {
        return jsonResponse(
          { detail: 'Invalid or expired access token' },
          { ok: false, status: 401 },
        )
      }
      return undefined
    })

    const wrapper = await mountApp()

    expect(wrapper.find('.home-view').exists()).toBe(true)
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
    expect(wrapper.find('.auth-alert').exists()).toBe(false)
  })

  it('keeps the home page usable when restoring a saved session cannot reach the server', async () => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'stored-token')
    installFetch((url) => {
      if (url === '/api/auth/me') {
        return Promise.reject(new TypeError('Failed to fetch'))
      }
      return undefined
    })
    const wrapper = await mountApp()

    expect(wrapper.find('.home-view').exists()).toBe(true)
    expect(wrapper.find('.login-button').exists()).toBe(false)
    expect(wrapper.find('.signup-button').exists()).toBe(false)
    expect(wrapper.find('.auth-alert').exists()).toBe(false)
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe('stored-token')
  })
})
