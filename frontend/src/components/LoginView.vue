<script setup>
import { computed, ref } from 'vue'
import BrandMark from './BrandMark.vue'
import GoogleSignInButton from './GoogleSignInButton.vue'

defineProps({
  authenticating: {
    type: Boolean,
    default: false,
  },
  error: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['credential'])

const MODE_CONTENT = {
  signin: {
    kicker: 'Welcome back',
    title: 'Sign in to ToolBox',
    description:
      'Use your Google account to pick up right where you left off. Your favourite tools are waiting.',
  },
  register: {
    kicker: 'Create your free account',
    title: 'Join ToolBox in seconds',
    description:
      'Skip the sign-up form. Continue with Google and your workspace is ready straight away.',
  },
}

const mode = ref('signin')
const content = computed(() => MODE_CONTENT[mode.value])
</script>

<template>
  <div class="auth-page">
    <div class="auth-layout">
      <aside class="brand-panel" aria-label="About ToolBox">
        <div class="brand-panel__top">
          <BrandMark tone="light" />
          <span class="brand-panel__tag">100+ tools. One tab.</span>
        </div>

        <div class="brand-panel__body">
          <span class="eyebrow">
            <span class="eyebrow__dot" aria-hidden="true"></span>
            Your digital workbench
          </span>
          <h2>
            Every tool you need,
            <span>in one tidy box.</span>
          </h2>
          <p class="brand-panel__lead">
            Merge PDFs, compress images, generate QR codes, and finish everyday
            tasks without bouncing between tabs.
          </p>

          <div class="tool-board" aria-hidden="true">
            <div class="tool-board__grid">
              <div class="tool-tile">
                <span class="tool-icon tool-icon--coral">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                    <path d="M7 3.5h6.5L17 7v13.5H7z" stroke-linejoin="round" />
                    <path d="M13.5 3.5V7H17" stroke-linejoin="round" />
                    <path d="M9.5 12.5h5M9.5 16h3.5" stroke-linecap="round" />
                  </svg>
                </span>
                <span class="tool-tile__copy">
                  <strong>PDF Toolkit</strong>
                  <span>Merge, split &amp; compress</span>
                </span>
              </div>

              <div class="tool-tile">
                <span class="tool-icon tool-icon--violet">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                    <rect x="3.5" y="5" width="17" height="14" rx="3" />
                    <circle cx="8.5" cy="9.5" r="1.4" fill="currentColor" stroke="none" />
                    <path d="M5.5 16.5 10 12l3.2 3.2 2-2 3.3 3.3" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </span>
                <span class="tool-tile__copy">
                  <strong>Image Studio</strong>
                  <span>Compress, crop &amp; convert</span>
                </span>
              </div>

              <div class="tool-tile">
                <span class="tool-icon tool-icon--mint">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                    <rect x="4" y="4" width="6" height="6" rx="1.5" />
                    <rect x="14" y="4" width="6" height="6" rx="1.5" />
                    <rect x="4" y="14" width="6" height="6" rx="1.5" />
                    <path d="M14 14h2.5v2.5H14zM17.5 17.5H20V20h-2.5zM14 19.5h1M19.5 14H20" stroke-linecap="round" />
                  </svg>
                </span>
                <span class="tool-tile__copy">
                  <strong>QR &amp; Barcodes</strong>
                  <span>Create &amp; scan instantly</span>
                </span>
              </div>

              <div class="tool-tile">
                <span class="tool-icon tool-icon--amber">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                    <path d="M13 3.5 6.5 13H12l-1 7.5L17.5 11H12z" stroke-linejoin="round" />
                  </svg>
                </span>
                <span class="tool-tile__copy">
                  <strong>Daily Utilities</strong>
                  <span>Calculators, clocks &amp; more</span>
                </span>
              </div>
            </div>

            <div class="verified-chip">
              <span class="verified-chip__icon">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="m3.5 8.3 3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <span class="verified-chip__copy">
                <strong>Google verified</strong>
                <span>One secure sign-in</span>
              </span>
            </div>
          </div>
        </div>

        <ul class="brand-panel__stats">
          <li>
            <strong>100+</strong>
            <span>smart tools</span>
          </li>
          <li>
            <strong>0</strong>
            <span>passwords to remember</span>
          </li>
          <li>
            <strong>1-click</strong>
            <span>Google sign-in</span>
          </li>
        </ul>
      </aside>

      <main class="auth-panel">
        <div class="mobile-brand">
          <BrandMark tone="dark" />
        </div>

        <section class="auth-card" aria-labelledby="auth-heading">
          <div class="auth-card__top">
            <span class="secure-pill">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
                <rect x="4" y="9" width="12" height="8" rx="2.5" />
                <path d="M7 9V6.8a3 3 0 0 1 6 0V9" stroke-linecap="round" />
              </svg>
              Google-secured access
            </span>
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

          <div class="auth-card__intro" aria-live="polite">
            <p class="auth-card__kicker">{{ content.kicker }}</p>
            <h1 id="auth-heading">{{ content.title }}</h1>
            <p class="auth-card__copy">{{ content.description }}</p>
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

          <div class="auth-divider"><span>One tap. No passwords.</span></div>

          <ul class="auth-perks">
            <li>
              <span class="perk-check" aria-hidden="true">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2">
                  <path d="m3.5 8.3 3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <span>New here? Your account is created automatically on first sign-in.</span>
            </li>
            <li>
              <span class="perk-check" aria-hidden="true">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2">
                  <path d="m3.5 8.3 3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <span>We only receive your name, email, and Google profile photo.</span>
            </li>
          </ul>

          <p class="auth-legal">
            By continuing, you agree to ToolBox’s Terms of Service and Privacy Policy.
          </p>
        </section>

        <p class="auth-panel__foot">
          Protected by short-lived access tokens <span aria-hidden="true">·</span> ToolBox © 2026
        </p>
      </main>
    </div>
  </div>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  background: var(--canvas);
}

.auth-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.94fr) minmax(0, 1.06fr);
  min-height: 100vh;
}

/* Brand panel */
.brand-panel {
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 2rem;
  overflow: hidden;
  padding: clamp(2rem, 4.2vw, 3.75rem);
  color: #fff;
  background:
    radial-gradient(circle at 88% 12%, rgba(255, 122, 74, 0.22), transparent 28%),
    radial-gradient(circle at 8% 92%, rgba(124, 108, 255, 0.2), transparent 32%),
    linear-gradient(155deg, #19223c 0%, #11182c 58%, #0c1120 100%);
}

.brand-panel::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background-image: radial-gradient(rgba(255, 255, 255, 0.09) 1px, transparent 1px);
  background-size: 26px 26px;
  mask-image: linear-gradient(125deg, rgba(0, 0, 0, 0.7), transparent 62%);
}

.brand-panel::after {
  content: '';
  position: absolute;
  right: -7rem;
  bottom: -9rem;
  z-index: -1;
  width: 24rem;
  height: 24rem;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 50%;
  box-shadow:
    0 0 0 3.5rem rgba(255, 255, 255, 0.025),
    0 0 0 7rem rgba(255, 255, 255, 0.018);
}

.brand-panel__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.brand-panel__tag {
  padding: 0.45rem 0.85rem;
  color: rgba(255, 255, 255, 0.72);
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.brand-panel__body {
  width: 100%;
  max-width: 33rem;
  padding: clamp(1rem, 4vh, 2.5rem) 0;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  color: #ffc7a3;
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.eyebrow__dot {
  width: 0.45rem;
  height: 0.45rem;
  background: #ff8c5d;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgba(255, 140, 93, 0.18);
}

.brand-panel h2 {
  margin: 1.05rem 0 1.15rem;
  color: #fff;
  font-family: var(--font-display);
  font-size: clamp(2.35rem, 4.1vw, 3.85rem);
  font-weight: 800;
  line-height: 1.03;
  letter-spacing: -0.05em;
  text-wrap: balance;
}

.brand-panel h2 span {
  display: block;
  color: transparent;
  background: linear-gradient(100deg, #ffd08f 0%, #ff9b69 44%, #ff6d5a 100%);
  -webkit-background-clip: text;
  background-clip: text;
}

.brand-panel__lead {
  max-width: 28rem;
  margin: 0;
  color: rgba(255, 255, 255, 0.66);
  font-size: 1rem;
  line-height: 1.7;
}

.tool-board {
  position: relative;
  width: min(100%, 29rem);
  margin-top: 2.1rem;
  padding-bottom: 1.6rem;
}

.tool-board__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.tool-tile {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.8rem;
  background: rgba(255, 255, 255, 0.065);
  border: 1px solid rgba(255, 255, 255, 0.11);
  border-radius: 1rem;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(10px);
}

.tool-icon {
  display: grid;
  place-items: center;
  width: 2.25rem;
  height: 2.25rem;
  flex: none;
  border-radius: 0.7rem;
}

.tool-icon svg {
  width: 1.2rem;
  height: 1.2rem;
}

.tool-icon--coral {
  color: #ffb49a;
  background: rgba(255, 107, 61, 0.2);
}

.tool-icon--violet {
  color: #c5bcff;
  background: rgba(124, 108, 255, 0.24);
}

.tool-icon--mint {
  color: #8ff0cc;
  background: rgba(62, 207, 154, 0.2);
}

.tool-icon--amber {
  color: #ffdd9e;
  background: rgba(255, 198, 92, 0.2);
}

.tool-tile__copy {
  display: flex;
  flex-direction: column;
  gap: 0.16rem;
  min-width: 0;
}

.tool-tile__copy strong {
  overflow: hidden;
  color: #fff;
  font-size: 0.84rem;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tool-tile__copy span {
  overflow: hidden;
  color: rgba(255, 255, 255, 0.5);
  font-size: 0.71rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.verified-chip {
  position: absolute;
  right: -0.4rem;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.6rem 0.9rem 0.6rem 0.65rem;
  color: var(--ink-900);
  background: #fff;
  border-radius: 1rem;
  box-shadow: 0 18px 35px -16px rgba(0, 0, 0, 0.55);
  transform: rotate(-2deg);
}

.verified-chip__icon {
  display: grid;
  place-items: center;
  width: 1.85rem;
  height: 1.85rem;
  color: #fff;
  background: var(--success);
  border-radius: 0.6rem;
}

.verified-chip__icon svg {
  width: 0.9rem;
  height: 0.9rem;
}

.verified-chip__copy {
  display: flex;
  flex-direction: column;
  gap: 0.08rem;
  line-height: 1.2;
}

.verified-chip__copy strong {
  font-size: 0.78rem;
  font-weight: 750;
}

.verified-chip__copy span {
  color: var(--muted);
  font-size: 0.68rem;
}

.brand-panel__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, auto));
  justify-content: start;
  gap: clamp(1.2rem, 3.2vw, 2.8rem);
  margin: 0;
  padding: 1.4rem 0 0;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  list-style: none;
}

.brand-panel__stats li {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.brand-panel__stats strong {
  color: #fff;
  font-family: var(--font-display);
  font-size: 1.3rem;
  font-weight: 750;
  letter-spacing: -0.03em;
}

.brand-panel__stats span {
  color: rgba(255, 255, 255, 0.48);
  font-size: 0.75rem;
  white-space: nowrap;
}

/* Auth panel */
.auth-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  padding: clamp(2rem, 5vw, 4rem) clamp(1.25rem, 5vw, 4.5rem);
  background:
    radial-gradient(circle at 88% 8%, rgba(255, 107, 61, 0.15), transparent 30%),
    radial-gradient(circle at 6% 94%, rgba(124, 108, 255, 0.11), transparent 28%),
    var(--canvas);
}

.auth-panel::before {
  content: '';
  position: absolute;
  top: 2.2rem;
  right: 2.2rem;
  width: 6.5rem;
  height: 6.5rem;
  background-image: radial-gradient(var(--line-strong) 1.3px, transparent 1.3px);
  background-size: 13px 13px;
  opacity: 0.75;
  pointer-events: none;
}

.mobile-brand {
  display: none;
}

.auth-card {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 28rem;
  padding: clamp(1.6rem, 3.6vw, 2.6rem);
  background: rgba(255, 255, 255, 0.93);
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: 1.9rem;
  box-shadow:
    0 36px 80px -38px rgba(20, 25, 43, 0.38),
    0 8px 24px -16px rgba(20, 25, 43, 0.12),
    0 0 0 1px rgba(20, 25, 43, 0.04);
  backdrop-filter: blur(14px);
  animation: card-in 0.5s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.auth-card__top {
  display: flex;
  justify-content: flex-start;
}

.secure-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  padding: 0.4rem 0.72rem;
  color: var(--success);
  background: var(--success-bg);
  border: 1px solid rgba(18, 155, 103, 0.16);
  border-radius: 999px;
  font-size: 0.73rem;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.secure-pill svg {
  width: 0.95rem;
  height: 0.95rem;
}

.mode-switch {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.25rem;
  margin-top: 1.35rem;
  padding: 0.28rem;
  background: #f1eee7;
  border-radius: 0.95rem;
}

.mode-switch__option {
  padding: 0.66rem 0.6rem;
  color: var(--muted);
  background: transparent;
  border: 0;
  border-radius: 0.72rem;
  font-size: 0.86rem;
  font-weight: 650;
  transition:
    color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}

.mode-switch__option:hover {
  color: var(--ink-800);
}

.mode-switch__option.is-active {
  color: var(--ink-950);
  background: #fff;
  box-shadow:
    0 1px 2px rgba(20, 25, 43, 0.08),
    0 5px 14px -8px rgba(20, 25, 43, 0.2);
}

.auth-card__intro {
  margin-top: 1.65rem;
}

.auth-card__kicker {
  margin: 0;
  color: var(--accent-strong);
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}

.auth-card h1 {
  margin: 0.5rem 0 0.7rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(1.8rem, 3vw, 2.15rem);
  font-weight: 800;
  line-height: 1.12;
  letter-spacing: -0.04em;
  text-wrap: balance;
}

.auth-card__copy {
  margin: 0;
  color: var(--muted);
  font-size: 0.95rem;
  line-height: 1.65;
}

.auth-alert {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
  margin-top: 1.25rem;
  padding: 0.8rem 0.9rem;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
  border-radius: 0.95rem;
  font-size: 0.87rem;
  font-weight: 550;
  line-height: 1.5;
}

.auth-alert svg {
  width: 1.1rem;
  height: 1.1rem;
  flex: none;
  margin-top: 0.12rem;
}

.google-area {
  position: relative;
  margin-top: 1.55rem;
  border-radius: 999px;
}

.google-area.is-busy > :first-child {
  opacity: 0.35;
  filter: saturate(0.5);
  pointer-events: none;
}

.auth-busy {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  min-height: 48px;
  color: var(--ink-900);
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 650;
  backdrop-filter: blur(4px);
}

.auth-divider {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  margin: 1.55rem 0 1.1rem;
  color: var(--muted-light);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
}

.auth-divider::before,
.auth-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--line);
}

.auth-perks {
  display: grid;
  gap: 0.68rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.auth-perks li {
  display: flex;
  align-items: flex-start;
  gap: 0.62rem;
  color: var(--ink-700);
  font-size: 0.87rem;
  line-height: 1.5;
}

.perk-check {
  display: grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  flex: none;
  margin-top: 0.12rem;
  color: var(--success);
  background: var(--success-bg);
  border-radius: 50%;
}

.perk-check svg {
  width: 0.7rem;
  height: 0.7rem;
}

.auth-legal {
  margin: 1.35rem 0 0;
  color: var(--muted-light);
  font-size: 0.74rem;
  line-height: 1.55;
  text-align: center;
}

.auth-panel__foot {
  position: relative;
  z-index: 1;
  margin: 1.6rem 0 0;
  color: var(--muted-light);
  font-size: 0.74rem;
  text-align: center;
}

.auth-panel__foot span {
  margin: 0 0.25rem;
}

@keyframes card-in {
  from {
    opacity: 0;
    transform: translateY(14px) scale(0.99);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@media (max-width: 1100px) {
  .brand-panel__tag {
    display: none;
  }

  .brand-panel__top {
    justify-content: flex-start;
  }
}

@media (max-width: 960px) {
  .auth-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .brand-panel {
    display: none;
  }

  .auth-panel {
    min-height: 100vh;
    padding: 2.2rem 1.25rem 1.75rem;
  }

  .mobile-brand {
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: center;
    margin-bottom: 1.4rem;
  }

  .auth-panel::before {
    top: 1.4rem;
    right: 1.2rem;
    width: 4.8rem;
    height: 4.8rem;
  }
}

@media (max-width: 480px) {
  .auth-panel {
    padding: 1.5rem 1rem 1.25rem;
  }

  .auth-card {
    padding: 1.4rem 1.15rem 1.45rem;
    border-radius: 1.5rem;
  }

  .mode-switch {
    margin-top: 1.1rem;
  }

  .auth-card__intro {
    margin-top: 1.35rem;
  }

  .auth-card h1 {
    font-size: 1.72rem;
  }

  .auth-card__copy {
    font-size: 0.9rem;
  }

  .auth-divider {
    margin: 1.3rem 0 1rem;
    font-size: 0.65rem;
  }

  .auth-panel__foot {
    font-size: 0.7rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  .auth-card {
    animation: none;
  }

  .mode-switch__option {
    transition: none;
  }
}
</style>
