
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function readErrorMessage(response) {
  const fallback = `Request failed with status ${response.status}`
  let payload
  try {
    payload = await response.json()
  } catch {
    return fallback
  }

  const detail = payload?.detail
  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }
  if (Array.isArray(detail)) {
    const message = detail.find((item) => typeof item?.msg === 'string')?.msg
    if (message) {
      return message
    }
  }
  if (typeof payload?.message === 'string' && payload.message.trim()) {
    return payload.message
  }
  return fallback
}

export async function apiRequest(
  path,
  { method = 'GET', body, token, responseType = 'json' } = {},
) {
  const headers = { Accept: 'application/json' }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const options = { method, headers }
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  if (isFormData) {
    options.body = body
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options)
  } catch {
    throw new ApiError(
      'Unable to reach the server. Check your connection and try again.',
      0,
    )
  }

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status)
  }

  if (responseType === 'blob') {
    try {
      const blob = await response.blob()
      return { blob, headers: response.headers }
    } catch {
      throw new ApiError('The server returned an unexpected response.', response.status)
    }
  }

  try {
    return await response.json()
  } catch {
    throw new ApiError('The server returned an unexpected response.', response.status)
  }
}

export function exchangeGoogleCredential(credential) {
  return apiRequest('/api/auth/google', {
    method: 'POST',
    body: { credential },
  })
}

export function fetchCurrentUser(token) {
  return apiRequest('/api/auth/me', { token })
}
