import { beforeEach, describe, expect, it, vi } from 'vitest'

const SCRIPT_ID = 'google-identity-services'

function fakeGoogle() {
  return { accounts: { id: { initialize: vi.fn(), renderButton: vi.fn() } } }
}

beforeEach(() => {
  vi.resetModules()
  delete window.google
  document.getElementById(SCRIPT_ID)?.remove()
})

describe('loadGoogleIdentityScript', () => {
  it('resolves immediately when the Google library is already present', async () => {
    const google = fakeGoogle()
    window.google = google
    const { loadGoogleIdentityScript } = await import('./googleIdentity')

    await expect(loadGoogleIdentityScript()).resolves.toBe(google)
    expect(document.getElementById(SCRIPT_ID)).toBeNull()
  })

  it('loads the Google Identity Services script and resolves with window.google', async () => {
    const { loadGoogleIdentityScript } = await import('./googleIdentity')

    const promise = loadGoogleIdentityScript()
    const script = document.getElementById(SCRIPT_ID)

    expect(script).not.toBeNull()
    expect(script.src).toBe('https://accounts.google.com/gsi/client')
    expect(script.async).toBe(true)

    const google = fakeGoogle()
    window.google = google
    script.dispatchEvent(new Event('load'))

    await expect(promise).resolves.toBe(google)
  })

  it('shares one script load between concurrent callers', async () => {
    const { loadGoogleIdentityScript } = await import('./googleIdentity')

    const first = loadGoogleIdentityScript()
    const second = loadGoogleIdentityScript()

    expect(second).toBe(first)
    expect(document.querySelectorAll(`#${SCRIPT_ID}`)).toHaveLength(1)

    const google = fakeGoogle()
    window.google = google
    document.getElementById(SCRIPT_ID).dispatchEvent(new Event('load'))
    await expect(first).resolves.toBe(google)
  })

  it('rejects and removes the script when loading fails, then allows a retry', async () => {
    const { loadGoogleIdentityScript } = await import('./googleIdentity')

    const failed = loadGoogleIdentityScript()
    const script = document.getElementById(SCRIPT_ID)
    script.dispatchEvent(new Event('error'))

    await expect(failed).rejects.toThrow(/could not be loaded/i)
    expect(document.getElementById(SCRIPT_ID)).toBeNull()

    const google = fakeGoogle()
    window.google = google
    await expect(loadGoogleIdentityScript()).resolves.toBe(google)
  })

  it('rejects when the script loads without exposing the Google library', async () => {
    const { loadGoogleIdentityScript } = await import('./googleIdentity')

    const promise = loadGoogleIdentityScript()
    document.getElementById(SCRIPT_ID).dispatchEvent(new Event('load'))

    await expect(promise).rejects.toThrow(/could not be loaded/i)
  })
})
