import { computed, ref } from 'vue'
import {
  ApiError,
  exchangeGoogleCredential,
  fetchCurrentUser,
} from '../api/auth'

export const AUTH_TOKEN_STORAGE_KEY = 'toolbox.access_token'

function readStoredToken(storage) {
  try {
    return storage?.getItem(AUTH_TOKEN_STORAGE_KEY) || ''
  } catch {
    return ''
  }
}

function writeStoredToken(storage, token) {
  try {
    storage?.setItem(AUTH_TOKEN_STORAGE_KEY, token)
  } catch {
    // The session still works in memory when storage is unavailable.
  }
}

function removeStoredToken(storage) {
  try {
    storage?.removeItem(AUTH_TOKEN_STORAGE_KEY)
  } catch {
    // Ignore storage failures while clearing an in-memory session.
  }
}

export function useAuth({
  storage = typeof window !== 'undefined' ? window.localStorage : null,
  api = { exchangeGoogleCredential, fetchCurrentUser },
} = {}) {
  const initialToken = readStoredToken(storage)
  const token = ref(initialToken)
  const user = ref(null)
  const status = ref(initialToken ? 'restoring' : 'anonymous')
  const error = ref('')

  const isAuthenticated = computed(
    () => status.value === 'authenticated' && user.value !== null,
  )

  function clearSession() {
    token.value = ''
    user.value = null
    removeStoredToken(storage)
  }

  async function restoreSession() {
    if (!token.value) {
      status.value = 'anonymous'
      return
    }

    status.value = 'restoring'
    error.value = ''
    try {
      user.value = await api.fetchCurrentUser(token.value)
      status.value = 'authenticated'
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        clearSession()
        status.value = 'anonymous'
        return
      }
      status.value = 'anonymous'
      error.value =
        caught instanceof ApiError
          ? caught.message
          : 'Unable to restore your session. Please sign in again.'
    }
  }

  async function loginWithGoogle(credential) {
    if (status.value === 'authenticating') {
      return null
    }

    status.value = 'authenticating'
    error.value = ''
    try {
      const payload = await api.exchangeGoogleCredential(credential)
      if (!payload?.access_token || !payload?.user) {
        throw new ApiError('The server returned an incomplete sign-in response.', 0)
      }

      token.value = payload.access_token
      user.value = payload.user
      writeStoredToken(storage, payload.access_token)
      status.value = 'authenticated'
      return payload
    } catch (caught) {
      clearSession()
      status.value = 'anonymous'
      error.value =
        caught instanceof ApiError ? caught.message : 'Sign-in failed. Please try again.'
      return null
    }
  }

  function logout() {
    clearSession()
    error.value = ''
    status.value = 'anonymous'
  }

  function expireSession(message = 'Your session expired. Please sign in again.') {
    clearSession()
    error.value = message
    status.value = 'anonymous'
  }

  return {
    token,
    status,
    user,
    error,
    isAuthenticated,
    restoreSession,
    loginWithGoogle,
    logout,
    expireSession,
  }
}
