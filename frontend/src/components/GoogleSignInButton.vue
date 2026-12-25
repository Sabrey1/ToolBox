<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { loadGoogleIdentityScript } from '../services/googleIdentity'

const emit = defineEmits(['credential'])

const CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim()
const LOAD_ERROR = 'Google sign-in couldn’t load. Check your connection and try again.'
const MISSING_CONFIG_ERROR =
  'Google sign-in isn’t configured yet. Add VITE_GOOGLE_CLIENT_ID to frontend/.env and restart the dev server.'
const MISSING_CREDENTIAL_ERROR =
  'Google did not return a sign-in credential. Please try again.'

const buttonRef = ref(null)
const loading = ref(true)
const error = ref('')
const canRetry = ref(false)

let disposed = false
let googleApi = null
let lastWidth = 0
let resizeAttached = false

function measureWidth() {
  const available = Math.floor(buttonRef.value?.clientWidth || 0)
  return Math.min(360, Math.max(200, available || 320))
}

function renderGoogleButton(google) {
  if (!buttonRef.value) {
    return
  }
  const width = measureWidth()
  lastWidth = width
  buttonRef.value.replaceChildren()
  google.accounts.id.renderButton(buttonRef.value, {
    type: 'standard',
    theme: 'outline',
    size: 'large',
    text: 'continue_with',
    shape: 'pill',
    logo_alignment: 'center',
    width,
  })
}

function handleResize() {
  if (!googleApi || loading.value || error.value) {
    return
  }
  if (measureWidth() !== lastWidth) {
    renderGoogleButton(googleApi)
  }
}

function handleCredentialResponse(response) {
  const credential = response?.credential
  if (typeof credential !== 'string' || !credential.trim()) {
    error.value = MISSING_CREDENTIAL_ERROR
    canRetry.value = true
    return
  }
  emit('credential', credential)
}

async function startGoogleFlow() {
  error.value = ''
  canRetry.value = false
  loading.value = true

  if (!CLIENT_ID) {
    loading.value = false
    error.value = MISSING_CONFIG_ERROR
    return
  }

  try {
    const google = await loadGoogleIdentityScript()
    if (disposed) {
      return
    }

    google.accounts.id.initialize({
      client_id: CLIENT_ID,
      callback: handleCredentialResponse,
      auto_select: false,
      cancel_on_tap_outside: true,
      ux_mode: 'popup',
      context: 'signin',
    })
    googleApi = google

    await nextTick()
    if (disposed) {
      return
    }
    renderGoogleButton(google)
    loading.value = false

    if (!resizeAttached) {
      window.addEventListener('resize', handleResize)
      resizeAttached = true
    }
  } catch (caught) {
    if (disposed) {
      return
    }
    loading.value = false
    error.value = caught instanceof Error && caught.message ? caught.message : LOAD_ERROR
    canRetry.value = true
  }
}

function retry() {
  startGoogleFlow()
}

onMounted(() => {
  startGoogleFlow()
})

onBeforeUnmount(() => {
  disposed = true
  if (resizeAttached) {
    window.removeEventListener('resize', handleResize)
    resizeAttached = false
  }
})
</script>

<template>
  <div class="google-signin">
    <div
      v-show="!error"
      ref="buttonRef"
      class="google-button"
      :class="{ 'is-loading': loading }"
      :aria-hidden="loading || Boolean(error)"
    ></div>

    <div v-if="loading" class="google-loading" role="status" aria-live="polite">
      <span class="spinner" aria-hidden="true"></span>
      <span>Loading Google sign-in…</span>
    </div>

    <div v-if="error" class="google-error" role="alert">
      <span>{{ error }}</span>
      <button
        v-if="canRetry"
        type="button"
        class="google-retry"
        @click="retry"
      >
        Try again
      </button>
    </div>
  </div>
</template>

<style scoped>
.google-signin {
  position: relative;
  width: 100%;
}

.google-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 48px;
}

.google-button.is-loading {
  visibility: hidden;
  pointer-events: none;
}

.google-loading {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  min-height: 48px;
  color: var(--ink-700);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  box-shadow: 0 1px 2px rgba(20, 25, 43, 0.05);
  font-size: 0.92rem;
  font-weight: 600;
}

.google-error {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.65rem;
  padding: 0.9rem 1rem;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
  border-radius: 1rem;
  font-size: 0.88rem;
  line-height: 1.5;
}

.google-retry {
  padding: 0.38rem 0.85rem;
  color: var(--danger);
  background: #fff;
  border: 1px solid var(--danger-border);
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 700;
  transition:
    background-color 0.2s ease,
    transform 0.2s ease;
}

.google-retry:hover {
  background: #fff7f6;
  transform: translateY(-1px);
}

@media (prefers-reduced-motion: reduce) {
  .google-retry {
    transition: none;
  }
}
</style>
