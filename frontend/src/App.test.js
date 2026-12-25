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

const AUTH_PAYLOAD = {
  access_token: 'jwt-access-token',
  token_type: 'bearer',
  expires_in: 1800,
  is_new_user: false,
  user: USER,
}

function jsonResponse(body, { ok = true, status = 200 } = {}) {
  return { ok, status, json: vi.fn().mockResolvedValue(body) }
}

function stubGoogle() {
  const google = {
    accounts: {
      id: {
        initialize: vi.fn(),
        renderButton: vi.fn(),
      },
    },
  }
  window.google = google
  return google
}

async function mountApp() {
  const wrapper = mount(App)
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'test-client-id.apps.googleusercontent.com')
  localStorage.clear()
  delete window.google
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  delete window.google
  localStorage.clear()
})

describe('App auth flow', () => {
  it('switches between sign-in and create-account copy on the Google card', async () => {
    stubGoogle()
    const wrapper = await mountApp()

    expect(wrapper.text()).toContain('Sign in to ToolBox')

    await wrapper.find('[aria-pressed="false"]').trigger('click')

    expect(wrapper.text()).toContain('Join ToolBox in seconds')
    expect(wrapper.find('[aria-pressed="true"]').text()).toBe('Create account')

    await wrapper.find('[aria-pressed="false"]').trigger('click')
    expect(wrapper.text()).toContain('Sign in to ToolBox')
  })

  it('signs in with a Google credential, shows the protected dashboard, and logs out', async () => {
    const google = stubGoogle()
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(AUTH_PAYLOAD))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = await mountApp()

    const config = google.accounts.id.initialize.mock.calls[0][0]
    config.callback({ credential: 'google-id-token' })
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith('/api/auth/google', {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ credential: 'google-id-token' }),
    })
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe('jwt-access-token')

    const dashboardText = wrapper.text()
    expect(dashboardText).toContain('Welcome back, Ada.')
    expect(dashboardText).toContain('ada@example.com')
    expect(dashboardText).toContain('Account details')
    expect(dashboardText).not.toContain('Sign in to ToolBox')

    await wrapper.find('.signout-button').trigger('click')

    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(wrapper.find('.dashboard').exists()).toBe(false)
  })

  it('opens Image to Text from the dashboard, returns, and signs out from the tool', async () => {
    const google = stubGoogle()
    const fetchMock = vi.fn().mockImplementation((url) => {
      if (url === '/api/auth/google') {
        return Promise.resolve(jsonResponse(AUTH_PAYLOAD))
      }
      if (url === '/api/tools/image-to-text/languages') {
        return Promise.resolve(
          jsonResponse({
            auto: 'Auto-detect (all 17 languages)',
            languages: [{ code: 'eng', label: 'English' }],
          }),
        )
      }
      return Promise.reject(new Error(`Unexpected request: ${url}`))
    })
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = await mountApp()

    google.accounts.id.initialize.mock.calls[0][0].callback({ credential: 'google-id-token' })
    await flushPromises()

    await wrapper.find('.open-ocr-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('#ocr-heading').text()).toBe('Turn images into editable text.')
    expect(wrapper.find('#ocr-language').text()).toContain('English')
    expect(wrapper.find('.dashboard').exists()).toBe(false)

    await wrapper.find('.back-button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.dashboard').exists()).toBe(true)

    await wrapper.find('.open-ocr-button').trigger('click')
    await flushPromises()
    await wrapper.find('.tool-signout-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
  })

  it('returns to sign-in with an error when Image to Text reports an expired session', async () => {
    const google = stubGoogle()
    const fetchMock = vi.fn().mockImplementation((url, options = {}) => {
      if (url === '/api/auth/google') {
        return Promise.resolve(jsonResponse(AUTH_PAYLOAD))
      }
      if (url === '/api/tools/image-to-text/languages') {
        return Promise.resolve(
          jsonResponse({ auto: 'Auto-detect (all 17 languages)', languages: [] }),
        )
      }
      if (url === '/api/tools/image-to-text' && options.method === 'POST') {
        return Promise.resolve(
          jsonResponse(
            { detail: 'Invalid or expired access token' },
            { ok: false, status: 401 },
          ),
        )
      }
      return Promise.reject(new Error(`Unexpected request: ${url}`))
    })
    vi.stubGlobal('fetch', fetchMock)
    const originalCreate = URL.createObjectURL
    const originalRevoke = URL.revokeObjectURL
    URL.createObjectURL = vi.fn(() => 'blob:test-preview')
    URL.revokeObjectURL = vi.fn()

    try {
      const wrapper = await mountApp()
      google.accounts.id.initialize.mock.calls[0][0].callback({ credential: 'google-id-token' })
      await flushPromises()

      await wrapper.find('.open-ocr-button').trigger('click')
      await flushPromises()

      const input = wrapper.find('input[type="file"]')
      Object.defineProperty(input.element, 'files', {
        value: [new File(['image'], 'sample.png', { type: 'image/png' })],
        configurable: true,
      })
      await input.trigger('change')
      await flushPromises()
      await wrapper.find('.extract-button').trigger('click')
      await flushPromises()

      expect(wrapper.find('.ocr-view').exists()).toBe(false)
      expect(wrapper.text()).toContain('Sign in to ToolBox')
      expect(wrapper.find('[role="alert"]').text()).toContain(
        'Your session expired. Please sign in again.',
      )
      expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
    } finally {
      URL.createObjectURL = originalCreate
      URL.revokeObjectURL = originalRevoke
    }
  })

  it('opens PDF to Word from the dashboard, returns, and signs out from the tool', async () => {
    const google = stubGoogle()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(AUTH_PAYLOAD)))
    const wrapper = await mountApp()

    google.accounts.id.initialize.mock.calls[0][0].callback({ credential: 'google-id-token' })
    await flushPromises()

    await wrapper.find('.open-pdf-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('#pdf-heading').text()).toBe('Convert PDFs into editable Word files.')
    expect(wrapper.find('.dashboard').exists()).toBe(false)

    await wrapper.find('.back-button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.dashboard').exists()).toBe(true)

    await wrapper.find('.open-pdf-button').trigger('click')
    await flushPromises()
    await wrapper.find('.tool-signout-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
  })

  it('restores a saved session through the protected /api/auth/me endpoint', async () => {
    stubGoogle()
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'stored-token')
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(USER))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = mount(App)

    expect(wrapper.text()).toContain('Restoring your session')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer stored-token',
      },
    })
    expect(wrapper.text()).toContain('Welcome back, Ada.')
  })

  it('returns to the login screen when a saved token is rejected', async () => {
    stubGoogle()
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'expired-token')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'Invalid or expired access token' }, { ok: false, status: 401 }),
      ),
    )
    const wrapper = await mountApp()

    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('shows the API error on the login card when the backend rejects the credential', async () => {
    const google = stubGoogle()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'Invalid or expired Google credential' }, { ok: false, status: 401 }),
      ),
    )
    const wrapper = await mountApp()

    google.accounts.id.initialize.mock.calls[0][0].callback({ credential: 'bad-token' })
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('Invalid or expired Google credential')
    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull()
  })

  it('shows a session restore error on the login card when the backend is unreachable', async () => {
    stubGoogle()
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, 'stored-token')
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const wrapper = await mountApp()

    expect(wrapper.text()).toContain('Sign in to ToolBox')
    expect(wrapper.find('[role="alert"]').text()).toMatch(/unable to reach the server/i)
    expect(localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe('stored-token')
  })
})
