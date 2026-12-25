import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, exchangeGoogleCredential, fetchCurrentUser } from './auth'

function jsonResponse(body, { ok = true, status = 200 } = {}) {
  return { ok, status, json: vi.fn().mockResolvedValue(body) }
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

describe('exchangeGoogleCredential', () => {
  it('posts the credential and returns the auth payload', async () => {
    const payload = {
      access_token: 'access-token',
      token_type: 'bearer',
      expires_in: 1800,
      is_new_user: true,
      user: { id: 1, name: 'Ada Lovelace', email: 'ada@example.com' },
    }
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(payload))
    vi.stubGlobal('fetch', fetchMock)

    const result = await exchangeGoogleCredential('google-credential')

    expect(fetchMock).toHaveBeenCalledWith('/api/auth/google', {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ credential: 'google-credential' }),
    })
    expect(result).toEqual(payload)
  })

  it('uses VITE_API_BASE_URL when configured', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.com/')
    vi.resetModules()
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ access_token: 't' }))
    vi.stubGlobal('fetch', fetchMock)
    const { exchangeGoogleCredential: exchangeWithBase } = await import('./auth')

    await exchangeWithBase('credential')

    expect(fetchMock.mock.calls[0][0]).toBe('https://api.example.com/api/auth/google')
  })

  it('surfaces a string error detail from the API', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'Invalid or expired Google credential' }, { ok: false, status: 401 }),
      ),
    )

    const error = await exchangeGoogleCredential('bad').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(401)
    expect(error.message).toBe('Invalid or expired Google credential')
  })

  it('surfaces the first validation message from a FastAPI 422 response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          { detail: [{ loc: ['body', 'credential'], msg: 'credential must not be blank', type: 'value_error' }] },
          { ok: false, status: 422 },
        ),
      ),
    )

    const error = await exchangeGoogleCredential('').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(422)
    expect(error.message).toBe('credential must not be blank')
  })

  it('falls back to a status message when the error body is not JSON', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        json: vi.fn().mockRejectedValue(new SyntaxError('not json')),
      }),
    )

    const error = await exchangeGoogleCredential('credential').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(500)
    expect(error.message).toBe('Request failed with status 500')
  })

  it('reports network failures as an unreachable server error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    const error = await exchangeGoogleCredential('credential').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(0)
    expect(error.message).toMatch(/unable to reach the server/i)
  })

  it('rejects a successful response that is not valid JSON', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: vi.fn().mockRejectedValue(new SyntaxError('Unexpected token')),
      }),
    )

    const error = await exchangeGoogleCredential('credential').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.message).toMatch(/unexpected response/i)
  })
})

describe('fetchCurrentUser', () => {
  it('calls the protected endpoint with the bearer token', async () => {
    const user = { id: 1, name: 'Ada Lovelace', email: 'ada@example.com' }
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(user))
    vi.stubGlobal('fetch', fetchMock)

    const result = await fetchCurrentUser('token-123')

    expect(fetchMock).toHaveBeenCalledWith('/api/auth/me', {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer token-123',
      },
    })
    expect(result).toEqual(user)
  })
})
