import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/auth'
import { AUTH_TOKEN_STORAGE_KEY, useAuth } from './useAuth'

const USER = {
  id: 7,
  name: 'Ada Lovelace',
  email: 'ada@example.com',
  avatar_url: 'https://example.com/ada.png',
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

function createStorage(initial = {}) {
  const entries = new Map(Object.entries(initial))
  return {
    getItem: vi.fn((key) => (entries.has(key) ? entries.get(key) : null)),
    setItem: vi.fn((key, value) => entries.set(key, value)),
    removeItem: vi.fn((key) => entries.delete(key)),
  }
}

function createApi() {
  return {
    exchangeGoogleCredential: vi.fn(),
    fetchCurrentUser: vi.fn(),
  }
}

describe('useAuth', () => {
  it('starts anonymous when no token is stored', () => {
    const auth = useAuth({ storage: createStorage(), api: createApi() })

    expect(auth.status.value).toBe('anonymous')
    expect(auth.user.value).toBeNull()
    expect(auth.isAuthenticated.value).toBe(false)
  })

  it('restores a stored session through the protected endpoint', async () => {
    const storage = createStorage({ [AUTH_TOKEN_STORAGE_KEY]: 'stored-token' })
    const api = createApi()
    api.fetchCurrentUser.mockResolvedValue(USER)
    const auth = useAuth({ storage, api })

    expect(auth.status.value).toBe('restoring')
    await auth.restoreSession()

    expect(api.fetchCurrentUser).toHaveBeenCalledWith('stored-token')
    expect(auth.status.value).toBe('authenticated')
    expect(auth.user.value).toEqual(USER)
    expect(auth.isAuthenticated.value).toBe(true)
    expect(auth.error.value).toBe('')
  })

  it('clears a stored token rejected with 401 during restore', async () => {
    const storage = createStorage({ [AUTH_TOKEN_STORAGE_KEY]: 'expired-token' })
    const api = createApi()
    api.fetchCurrentUser.mockRejectedValue(new ApiError('Invalid or expired access token', 401))
    const auth = useAuth({ storage, api })

    await auth.restoreSession()

    expect(storage.removeItem).toHaveBeenCalledWith(AUTH_TOKEN_STORAGE_KEY)
    expect(auth.status.value).toBe('anonymous')
    expect(auth.user.value).toBeNull()
    expect(auth.error.value).toBe('')
  })

  it('keeps the stored token and shows an error when restore cannot reach the server', async () => {
    const storage = createStorage({ [AUTH_TOKEN_STORAGE_KEY]: 'stored-token' })
    const api = createApi()
    api.fetchCurrentUser.mockRejectedValue(
      new ApiError('Unable to reach the server. Check your connection and try again.', 0),
    )
    const auth = useAuth({ storage, api })

    await auth.restoreSession()

    expect(storage.removeItem).not.toHaveBeenCalled()
    expect(auth.status.value).toBe('anonymous')
    expect(auth.error.value).toMatch(/unable to reach the server/i)
  })

  it('does not call the API when there is no stored token to restore', async () => {
    const api = createApi()
    const auth = useAuth({ storage: createStorage(), api })

    await auth.restoreSession()

    expect(api.fetchCurrentUser).not.toHaveBeenCalled()
    expect(auth.status.value).toBe('anonymous')
  })

  it('stores the token and user after a successful Google sign-in', async () => {
    const storage = createStorage()
    const api = createApi()
    let resolveExchange
    api.exchangeGoogleCredential.mockReturnValue(
      new Promise((resolve) => {
        resolveExchange = resolve
      }),
    )
    const auth = useAuth({ storage, api })

    const pending = auth.loginWithGoogle('google-id-token')
    expect(auth.status.value).toBe('authenticating')
    expect(auth.isAuthenticated.value).toBe(false)

    resolveExchange(AUTH_PAYLOAD)
    const result = await pending

    expect(api.exchangeGoogleCredential).toHaveBeenCalledWith('google-id-token')
    expect(storage.setItem).toHaveBeenCalledWith(AUTH_TOKEN_STORAGE_KEY, 'jwt-access-token')
    expect(auth.status.value).toBe('authenticated')
    expect(auth.user.value).toEqual(USER)
    expect(auth.isAuthenticated.value).toBe(true)
    expect(auth.error.value).toBe('')
    expect(result).toEqual(AUTH_PAYLOAD)
  })

  it('shows the API error and stays anonymous when Google sign-in fails', async () => {
    const storage = createStorage()
    const api = createApi()
    api.exchangeGoogleCredential.mockRejectedValue(
      new ApiError('Invalid or expired Google credential', 401),
    )
    const auth = useAuth({ storage, api })

    const result = await auth.loginWithGoogle('bad-credential')

    expect(result).toBeNull()
    expect(storage.setItem).not.toHaveBeenCalled()
    expect(auth.status.value).toBe('anonymous')
    expect(auth.user.value).toBeNull()
    expect(auth.isAuthenticated.value).toBe(false)
    expect(auth.error.value).toBe('Invalid or expired Google credential')
  })

  it('rejects an incomplete sign-in payload without storing a session', async () => {
    const storage = createStorage()
    const api = createApi()
    api.exchangeGoogleCredential.mockResolvedValue({ access_token: '', user: null })
    const auth = useAuth({ storage, api })

    const result = await auth.loginWithGoogle('credential')

    expect(result).toBeNull()
    expect(storage.setItem).not.toHaveBeenCalled()
    expect(auth.status.value).toBe('anonymous')
    expect(auth.error.value).toMatch(/incomplete sign-in response/i)
  })

  it('exposes the active access token and clears it when the session expires', async () => {
    const storage = createStorage()
    const api = createApi()
    api.exchangeGoogleCredential.mockResolvedValue(AUTH_PAYLOAD)
    const auth = useAuth({ storage, api })

    await auth.loginWithGoogle('google-id-token')
    expect(auth.token.value).toBe('jwt-access-token')

    auth.expireSession()

    expect(auth.token.value).toBe('')
    expect(auth.user.value).toBeNull()
    expect(auth.status.value).toBe('anonymous')
    expect(auth.isAuthenticated.value).toBe(false)
    expect(storage.removeItem).toHaveBeenCalledWith(AUTH_TOKEN_STORAGE_KEY)
    expect(auth.error.value).toMatch(/session expired/i)
  })

  it('clears the session on logout', async () => {
    const storage = createStorage({ [AUTH_TOKEN_STORAGE_KEY]: 'stored-token' })
    const api = createApi()
    api.fetchCurrentUser.mockResolvedValue(USER)
    const auth = useAuth({ storage, api })
    await auth.restoreSession()

    auth.logout()

    expect(storage.removeItem).toHaveBeenCalledWith(AUTH_TOKEN_STORAGE_KEY)
    expect(auth.status.value).toBe('anonymous')
    expect(auth.user.value).toBeNull()
    expect(auth.isAuthenticated.value).toBe(false)
    expect(auth.error.value).toBe('')
  })

  it('uses a friendly fallback for unexpected errors', async () => {
    const api = createApi()
    api.exchangeGoogleCredential.mockRejectedValue(new Error('boom'))
    const auth = useAuth({ storage: createStorage(), api })

    await auth.loginWithGoogle('credential')

    expect(auth.status.value).toBe('anonymous')
    expect(auth.error.value).toBe('Sign-in failed. Please try again.')
  })
})
