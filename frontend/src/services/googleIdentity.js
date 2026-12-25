const SCRIPT_ID = 'google-identity-services'
const SCRIPT_URL = 'https://accounts.google.com/gsi/client'
const LOAD_ERROR = 'Google sign-in could not be loaded. Check your connection and try again.'

let scriptPromise = null

export function loadGoogleIdentityScript() {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return Promise.reject(new Error('Google sign-in is only available in a browser.'))
  }

  if (window.google?.accounts?.id) {
    return Promise.resolve(window.google)
  }

  if (scriptPromise) {
    return scriptPromise
  }

  scriptPromise = new Promise((resolve, reject) => {
    const existing = document.getElementById(SCRIPT_ID)
    const script = existing || document.createElement('script')

    const cleanup = () => {
      script.removeEventListener('load', handleLoad)
      script.removeEventListener('error', handleError)
    }

    const fail = () => {
      cleanup()
      scriptPromise = null
      script.remove()
      reject(new Error(LOAD_ERROR))
    }

    function handleLoad() {
      cleanup()
      if (window.google?.accounts?.id) {
        resolve(window.google)
        return
      }
      fail()
    }

    function handleError() {
      fail()
    }

    script.addEventListener('load', handleLoad)
    script.addEventListener('error', handleError)

    if (!existing) {
      script.id = SCRIPT_ID
      script.src = SCRIPT_URL
      script.async = true
      document.head.appendChild(script)
    }
  })

  return scriptPromise
}
