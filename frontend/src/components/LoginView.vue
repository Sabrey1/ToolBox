<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import BrandMark from './BrandMark.vue'
import GoogleSignInButton from './GoogleSignInButton.vue'

const props = defineProps({
  authenticating: {
    type: Boolean,
    default: false,
  },
  error: {
    type: String,
    default: '',
  },
  initialMode: {
    type: String,
    default: 'signin',
    validator: (value) => ['signin', 'register'].includes(value),
  },
})

const emit = defineEmits(['credential', 'close'])

const MODE_CONTENT = {
  signin: {
    kicker: 'Optional account',
    title: 'Sign in to ToolBox',
    description:
      'Use your Google account to keep your ToolBox account handy. Every tool already works without login.',
  },
  register: {
    kicker: 'Create your free account',
    title: 'Join ToolBox in seconds',
    description:
      'Continue with Google to create an account. No sign-up form, no password to remember.',
  },
}

const mode = ref(props.initialMode === 'register' ? 'register' : 'signin')
const content = computed(() => MODE_CONTENT[mode.value])
const closeButton = ref(null)

function closeOnEscape(event) {
  if (event.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => {
  document.addEventListener('keydown', closeOnEscape)
  nextTick(() => closeButton.value?.focus())
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', closeOnEscape)
})
</script>

<template>
  <div
    class="auth-overlay"
    role="dialog"
    aria-modal="true"
    aria-labelledby="auth-heading"
    @click.self="emit('close')"
  >
    <section class="auth-dialog">
      <button
        ref="closeButton"
        type="button"
        class="auth-close-button"
        aria-label="Close login"
        @click="emit('close')"
      >
        <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true">
          <path d="m5.5 5.5 9 9M14.5 5.5l-9 9" stroke-linecap="round" />
        </svg>
      </button>

      <div class="auth-dialog__top">
        <BrandMark tone="dark" />
        <span class="secure-pill">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
            <rect x="4" y="9" width="12" height="8" rx="2.5" />
            <path d="M7 9V6.8a3 3 0 0 1 6 0V9" stroke-linecap="round" />
          </svg>
          Google-secured
        </span>
      </div>

      <div class="auth-intro" aria-live="polite">
        <p class="auth-kicker">{{ content.kicker }}</p>
        <h1 id="auth-heading">{{ content.title }}</h1>
        <p class="auth-copy">{{ content.description }}</p>
      </div>

      <div class="mode-switch" role="group" aria-label="Choose sign in or create account">
        <button
          type="button"
          class="mode-switch__option"
          :class="{ 'is-active': mode === 'signin' }"
          :aria-pressed="mode === 'signin'"
          @click="mode = 'signin'"
        >
          Sign in
        </button>
        <button
          type="button"
          class="mode-switch__option"
          :class="{ 'is-active': mode === 'register' }"
          :aria-pressed="mode === 'register'"
          @click="mode = 'register'"
        >
          Create account
        </button>
      </div>

      <div v-if="error" class="auth-alert" role="alert">
        <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <circle cx="10" cy="10" r="7.2" />
          <path d="M10 6.2v4.6M10 13.7v.2" stroke-linecap="round" />
        </svg>
        <span>{{ error }}</span>
      </div>

      <div class="google-area" :class="{ 'is-busy': authenticating }" :aria-busy="authenticating">
        <GoogleSignInButton @credential="emit('credential', $event)" />
        <div v-if="authenticating" class="auth-busy" role="status">
          <span class="spinner" aria-hidden="true"></span>
          <span>Signing you in…</span>
        </div>
      </div>

      <div class="auth-divider"><span>Login is optional</span></div>

      <p class="auth-guest-note">
        You can keep using Image to Text and PDF to Word without an account.
        Signing in only adds a ToolBox account and Google profile.
      </p>

      <button type="button" class="continue-guest-button" @click="emit('close')">
        Continue without login
      </button>

      <p class="auth-legal">
        By continuing with Google, you agree to ToolBox’s Terms of Service and Privacy Policy.
      </p>
    </section>
  </div>
</template>

<style scoped>
.auth-overlay {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  padding: 1rem;
  overflow-y: auto;
  background: rgba(18, 24, 43, 0.48);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.auth-dialog {
  position: relative;
  width: min(100%, 27rem);
  max-height: calc(100vh - 2rem);
  padding: clamp(1.35rem, 4vw, 2rem);
  overflow-y: auto;
  background: #fff;
  border: 1px solid rgba(255, 255, 255, 0.7);
  border-radius: 1.6rem;
  box-shadow:
    0 34px 80px -30px rgba(18, 24, 43, 0.6),
    0 8px 24px -16px rgba(18, 24, 43, 0.35);
  animation: auth-pop 0.22s ease-out;
}

.auth-close-button {
  position: absolute;
  top: 1rem;
  right: 1rem;
  display: grid;
  place-items: center;
  width: 2.25rem;
  height: 2.25rem;
  padding: 0;
  color: var(--ink-700);
  background: #f7f5f0;
  border: 1px solid var(--line);
  border-radius: 999px;
  transition:
    color 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.auth-close-button:hover {
  color: var(--ink-950);
  background: #fff;
  border-color: var(--line-strong);
}

.auth-close-button svg {
  width: 1rem;
  height: 1rem;
}

.auth-dialog__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding-right: 2.6rem;
}

.secure-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.35rem 0.6rem;
  color: var(--ink-700);
  background: #f7f5f0;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  white-space: nowrap;
}

.secure-pill svg {
  width: 0.85rem;
  height: 0.85rem;
}

.auth-intro {
  margin-top: 1.25rem;
}

.auth-kicker {
  margin: 0 0 0.35rem;
  color: var(--accent-strong);
  font-size: 0.7rem;
  font-weight: 750;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.auth-intro h1 {
  margin: 0;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(1.55rem, 4vw, 1.95rem);
  font-weight: 800;
  line-height: 1.1;
  letter-spacing: -0.04em;
}

.auth-copy {
  margin: 0.6rem 0 0;
  color: var(--muted);
  font-size: 0.86rem;
  line-height: 1.6;
}

.mode-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.25rem;
  margin-top: 1.2rem;
  padding: 0.25rem;
  background: #f5f2ec;
  border: 1px solid var(--line);
  border-radius: 0.9rem;
}

.mode-switch__option {
  padding: 0.58rem 0.7rem;
  color: var(--muted);
  background: transparent;
  border: 0;
  border-radius: 0.7rem;
  font-size: 0.8rem;
  font-weight: 700;
  transition:
    color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}

.mode-switch__option:hover:not(.is-active) {
  color: var(--ink-900);
}

.mode-switch__option.is-active {
  color: var(--ink-950);
  background: #fff;
  box-shadow: 0 4px 10px -6px rgba(20, 25, 43, 0.28);
}

.auth-alert {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 1rem;
  padding: 0.7rem 0.8rem;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
  border-radius: 0.85rem;
  font-size: 0.8rem;
  font-weight: 550;
  line-height: 1.45;
}

.auth-alert svg {
  width: 1.05rem;
  height: 1.05rem;
  flex: none;
  margin-top: 0.05rem;
}

.google-area {
  position: relative;
  display: flex;
  justify-content: center;
  min-height: 3rem;
  margin-top: 1.1rem;
}

.google-area.is-busy {
  pointer-events: none;
}

.auth-busy {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  color: var(--ink-800);
  background: rgba(255, 255, 255, 0.92);
  border-radius: 0.8rem;
  font-size: 0.8rem;
  font-weight: 650;
}

.auth-divider {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin: 1.2rem 0 0.85rem;
  color: var(--muted-light);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.auth-divider::before,
.auth-divider::after {
  height: 1px;
  flex: 1;
  background: var(--line);
  content: '';
}

.auth-guest-note {
  margin: 0;
  color: var(--muted);
  font-size: 0.8rem;
  line-height: 1.6;
  text-align: center;
}

.continue-guest-button {
  width: 100%;
  margin-top: 0.85rem;
  padding: 0.78rem 1rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 0.9rem;
  font-size: 0.84rem;
  font-weight: 750;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease,
    transform 0.2s ease;
}

.continue-guest-button:hover {
  background: #fbfaf7;
  border-color: var(--ink-700);
  transform: translateY(-1px);
}

.auth-legal {
  margin: 0.9rem 0 0;
  color: var(--muted-light);
  font-size: 0.68rem;
  line-height: 1.5;
  text-align: center;
}

@keyframes auth-pop {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.985);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@media (max-width: 480px) {
  .auth-dialog {
    padding: 1.25rem 1.05rem 1.15rem;
    border-radius: 1.35rem;
  }

  .secure-pill {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .auth-dialog {
    animation: none;
  }

  .auth-close-button,
  .mode-switch__option,
  .continue-guest-button {
    transition: none;
  }
}
</style>
