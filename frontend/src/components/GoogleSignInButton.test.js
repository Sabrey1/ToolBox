import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import GoogleSignInButton from './GoogleSignInButton.vue'

const SCRIPT_ID = 'google-identity-services'
const CLIENT_ID = 'test-client-id.apps.googleusercontent.com'

function fakeGoogle() {
  return {
    accounts: {
      id: {
        initialize: vi.fn(),
        renderButton: vi.fn(),
      },
    },
  }
}

beforeEach(() => {
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', CLIENT_ID)
  delete window.google
  document.getElementById(SCRIPT_ID)?.remove()
})

afterEach(() => {
  vi.unstubAllEnvs()
  delete window.google
  document.getElementById(SCRIPT_ID)?.remove()
})

describe('GoogleSignInButton', () => {
  it('shows a loading state, initializes Google with the client ID, and emits credentials', async () => {
    const google = fakeGoogle()
    window.google = google
    const wrapper = mount(GoogleSignInButton)

    expect(wrapper.text()).toContain('Loading Google sign-in')
    await flushPromises()

    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    expect(google.accounts.id.initialize).toHaveBeenCalledTimes(1)
    const config = google.accounts.id.initialize.mock.calls[0][0]
    expect(config).toMatchObject({
      client_id: CLIENT_ID,
      auto_select: false,
      cancel_on_tap_outside: true,
      ux_mode: 'popup',
    })
    expect(config.callback).toBeTypeOf('function')

    expect(google.accounts.id.renderButton).toHaveBeenCalledTimes(1)
    const [element, options] = google.accounts.id.renderButton.mock.calls[0]
    expect(element).toBe(wrapper.find('.google-button').element)
    expect(options).toMatchObject({
      type: 'standard',
      theme: 'outline',
      size: 'large',
      text: 'continue_with',
      shape: 'pill',
      logo_alignment: 'center',
    })
    expect(options.width).toBeGreaterThanOrEqual(200)
    expect(options.width).toBeLessThanOrEqual(360)

    config.callback({ credential: 'google-id-token' })

    expect(wrapper.emitted('credential')).toEqual([['google-id-token']])
  })

  it('shows a helpful message when the Google client ID is not configured', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
    const wrapper = mount(GoogleSignInButton)

    await flushPromises()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('Google sign-in isn’t configured yet')
    expect(alert.text()).toContain('VITE_GOOGLE_CLIENT_ID')
  })

  it('shows an error and allows retry when the Google script fails to load', async () => {
    const wrapper = mount(GoogleSignInButton)
    await flushPromises()

    const script = document.getElementById(SCRIPT_ID)
    expect(script).not.toBeNull()
    script.dispatchEvent(new Event('error'))
    await flushPromises()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toMatch(/could not be loaded/i)

    const google = fakeGoogle()
    window.google = google
    await wrapper.find('.google-retry').trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(google.accounts.id.initialize).toHaveBeenCalledTimes(1)
    expect(google.accounts.id.renderButton).toHaveBeenCalledTimes(1)
  })

  it('shows an error instead of emitting when Google returns no credential', async () => {
    const google = fakeGoogle()
    window.google = google
    const wrapper = mount(GoogleSignInButton)
    await flushPromises()

    google.accounts.id.initialize.mock.calls[0][0].callback({})
    await flushPromises()

    expect(wrapper.emitted('credential')).toBeUndefined()
    expect(wrapper.find('[role="alert"]').text()).toMatch(/did not return a sign-in credential/i)
  })
})
