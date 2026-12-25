<script setup>
import { computed, ref, watch } from 'vue'
import BrandMark from './BrandMark.vue'

const props = defineProps({
  user: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['logout', 'open-image-to-text', 'open-pdf-to-word'])

const avatarFailed = ref(false)

watch(
  () => props.user?.avatar_url,
  () => {
    avatarFailed.value = false
  },
)

const displayName = computed(() => props.user?.name?.trim() || 'ToolBox member')

const firstName = computed(() => displayName.value.split(/\s+/)[0] || 'there')

const initials = computed(() => {
  const parts = displayName.value.split(/\s+/).filter(Boolean)
  if (!parts.length) {
    return '?'
  }
  const first = parts[0][0]
  const last = parts.length > 1 ? parts[parts.length - 1][0] : ''
  return `${first}${last}`.toUpperCase()
})

const showAvatarImage = computed(
  () => Boolean(props.user?.avatar_url) && !avatarFailed.value,
)

const providerLabel = computed(() => {
  const provider = props.user?.provider
  if (!provider) {
    return 'Google'
  }
  return provider.charAt(0).toUpperCase() + provider.slice(1)
})

const roleLabel = computed(() => {
  const role = props.user?.role || 'user'
  return role.charAt(0).toUpperCase() + role.slice(1)
})

const memberSince = computed(() => {
  if (!props.user?.created_at) {
    return 'Recently'
  }
  const date = new Date(props.user.created_at)
  if (Number.isNaN(date.getTime())) {
    return 'Recently'
  }
  return new Intl.DateTimeFormat(undefined, {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  }).format(date)
})
</script>

<template>
  <div class="dashboard">
    <header class="topbar">
      <BrandMark tone="dark" />
      <nav class="topbar__nav" aria-label="Account">
        <span class="session-pill">
          <span class="session-pill__dot" aria-hidden="true"></span>
          Signed in
        </span>
        <button type="button" class="signout-button" @click="emit('logout')">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
            <path d="M8 3.5H5.2A1.7 1.7 0 0 0 3.5 5.2v9.6a1.7 1.7 0 0 0 1.7 1.7H8" stroke-linecap="round" />
            <path d="M12.5 6.2 16.3 10l-3.8 3.8M16 10H8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          Sign out
        </button>
      </nav>
    </header>

    <main class="dashboard__main">
      <section class="welcome-card" aria-labelledby="welcome-heading">
        <div class="welcome-card__copy">
          <span class="dashboard-eyebrow">Your workspace</span>
          <h1 id="welcome-heading">Welcome back, {{ firstName }}.</h1>
          <p>
            You’re in. Your profile below is fetched from a protected API route
            using the access token issued at sign-in.
          </p>
          <div class="chips">
            <span class="chip chip--success">
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="m3.5 8.3 3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              Google account verified
            </span>
            <span class="chip">{{ roleLabel }} access</span>
          </div>
        </div>

        <div class="avatar-wrap">
          <div class="avatar-ring">
            <img
              v-if="showAvatarImage"
              :src="user.avatar_url"
              :alt="`${displayName} profile photo`"
              referrerpolicy="no-referrer"
              @error="avatarFailed = true"
            />
            <span v-else class="avatar-initials" aria-hidden="true">{{ initials }}</span>
          </div>
          <span class="avatar-status" aria-hidden="true"></span>
        </div>
      </section>

      <section class="dashboard-grid" aria-label="Account overview">
        <article class="panel profile-panel">
          <header class="panel__header">
            <div>
              <span class="panel__eyebrow">Protected data</span>
              <h2>Account details</h2>
            </div>
            <span class="protected-badge">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <rect x="4" y="9" width="12" height="8" rx="2.5" />
                <path d="M7 9V6.8a3 3 0 0 1 6 0V9" stroke-linecap="round" />
              </svg>
              JWT protected
            </span>
          </header>

          <dl class="details-list">
            <div class="details-row">
              <dt>Full name</dt>
              <dd>{{ displayName }}</dd>
            </div>
            <div class="details-row">
              <dt>Email address</dt>
              <dd class="details-row__wrap">{{ user.email }}</dd>
            </div>
            <div class="details-row">
              <dt>Sign-in method</dt>
              <dd>
                <span class="provider-badge">
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path fill="#4285F4" d="M21.6 12.23c0-.71-.06-1.4-.18-2.05H12v3.88h5.38a4.6 4.6 0 0 1-2 3.02v2.5h3.24c1.9-1.75 2.98-4.33 2.98-7.35z" />
                    <path fill="#34A853" d="M12 22c2.7 0 4.97-.9 6.62-2.42l-3.24-2.5c-.9.6-2.05.96-3.38.96-2.6 0-4.8-1.76-5.6-4.12H3.06v2.58A10 10 0 0 0 12 22z" />
                    <path fill="#FBBC05" d="M6.4 13.92a6 6 0 0 1 0-3.84V7.5H3.06a10 10 0 0 0 0 9l3.34-2.58z" />
                    <path fill="#EA4335" d="M12 5.96c1.47 0 2.8.5 3.84 1.5l2.87-2.88C16.96 2.98 14.7 2 12 2a10 10 0 0 0-8.94 5.5L6.4 10.08C7.2 7.72 9.4 5.96 12 5.96z" />
                  </svg>
                  {{ providerLabel }}
                </span>
              </dd>
            </div>
            <div class="details-row">
              <dt>Member since</dt>
              <dd>{{ memberSince }}</dd>
            </div>
            <div class="details-row">
              <dt>Account ID</dt>
              <dd>#{{ user.id }}</dd>
            </div>
          </dl>
        </article>

        <aside class="panel session-panel" aria-labelledby="session-heading">
          <header class="panel__header">
            <div>
              <span class="panel__eyebrow">Access token</span>
              <h2 id="session-heading">Session security</h2>
            </div>
          </header>

          <ul class="session-list">
            <li>
              <span class="step-icon step-icon--green" aria-hidden="true">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="m3.5 8.3 3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <div>
                <strong>Google identity verified</strong>
                <span>Signature, issuer, audience, and expiry were checked on the server.</span>
              </div>
            </li>
            <li>
              <span class="step-icon step-icon--coral" aria-hidden="true">
                <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                  <circle cx="10" cy="10" r="2.2" />
                  <path d="M10 4v1.6M10 14.4V16M4 10h1.6M14.4 10H16M5.8 5.8l1.1 1.1M13.1 13.1l1.1 1.1M14.2 5.8l-1.1 1.1M6.9 13.1l-1.1 1.1" stroke-linecap="round" />
                </svg>
              </span>
              <div>
                <strong>JWT access token active</strong>
                <span>Every protected request carries your Bearer token.</span>
              </div>
            </li>
            <li>
              <span class="step-icon step-icon--violet" aria-hidden="true">
                <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                  <circle cx="10" cy="10" r="7" />
                  <path d="M10 6.2V10l2.5 1.6" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <div>
                <strong>Short-lived session</strong>
                <span>The token expires automatically. Sign out to clear it from this device.</span>
              </div>
            </li>
          </ul>

          <div class="session-note">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
              <path d="M10 2.8 16 5v4.6c0 3.5-2.4 6.4-6 7.6-3.6-1.2-6-4.1-6-7.6V5z" stroke-linejoin="round" />
              <path d="m7.2 10 1.9 1.9 3.7-4" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <span>ToolBox never sees your Google password.</span>
          </div>

          <button type="button" class="secondary-signout" @click="emit('logout')">
            Sign out of this device
          </button>
        </aside>
      </section>

      <section class="panel toolbox-panel" aria-labelledby="toolbox-heading">
        <div class="toolbox-panel__copy">
          <span class="panel__eyebrow">Available now</span>
          <h2 id="toolbox-heading">Turn images into editable text.</h2>
          <p>
            Upload a screenshot, receipt, sign, or scanned page. Image to Text
            reads 17 languages automatically, with a dedicated high-accuracy
            Khmer engine — free and right on this machine.
          </p>
          <button type="button" class="open-ocr-button" @click="emit('open-image-to-text')">
            Open Image to Text
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path d="M5 12h14M13 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
        </div>

        <div class="tool-visual" aria-hidden="true">
          <div class="tool-visual__card">
            <span class="tool-visual__tag">Image</span>
            <span class="tool-visual__preview">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                <rect x="3.5" y="4.5" width="17" height="15" rx="3" />
                <circle cx="8.5" cy="9.3" r="1.4" fill="currentColor" stroke="none" />
                <path d="m5.5 16.5 4.2-4.2 3.2 3.2 2.2-2.2 3.4 3.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--short"></span>
          </div>
          <span class="tool-visual__arrow">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M5 12h14M13 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <div class="tool-visual__card tool-visual__card--text">
            <span class="tool-visual__tag tool-visual__tag--text">Aa</span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--short"></span>
          </div>
        </div>
      </section>

      <section
        class="panel toolbox-panel toolbox-panel--pdf"
        aria-labelledby="pdf-toolbox-heading"
      >
        <div class="toolbox-panel__copy">
          <span class="panel__eyebrow panel__eyebrow--blue">New tool</span>
          <h2 id="pdf-toolbox-heading">Convert PDFs into editable Word files.</h2>
          <p>
            Upload a text-based PDF and download an editable .docx with its
            paragraphs, images, tables, and layout kept close to the original.
          </p>
          <button type="button" class="open-pdf-button" @click="emit('open-pdf-to-word')">
            Open PDF to Word
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path d="M5 12h14M13 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
        </div>

        <div class="tool-visual tool-visual--pdf" aria-hidden="true">
          <div class="tool-visual__card tool-visual__card--pdf">
            <span class="tool-visual__tag tool-visual__tag--pdf">PDF</span>
            <span class="tool-visual__preview tool-visual__preview--pdf">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                <path d="M7 3.5h6.5L17 7v13.5H7z" stroke-linejoin="round" />
                <path d="M13.5 3.5V7H17" stroke-linejoin="round" />
                <path d="M9.5 12h5M9.5 15.5h3.5" stroke-linecap="round" />
              </svg>
            </span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--short"></span>
          </div>
          <span class="tool-visual__arrow tool-visual__arrow--blue">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M5 12h14M13 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <div class="tool-visual__card tool-visual__card--word">
            <span class="tool-visual__tag tool-visual__tag--word">W</span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--long"></span>
            <span class="tool-visual__line tool-visual__line--short"></span>
          </div>
        </div>
      </section>
    </main>

    <footer class="dashboard__footer">
      ToolBox © 2026 <span aria-hidden="true">·</span> Secure sign-in with Google
    </footer>
  </div>
</template>

<style scoped>
.dashboard {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background:
    radial-gradient(circle at 88% -4%, rgba(255, 107, 61, 0.14), transparent 32%),
    radial-gradient(circle at 4% 48%, rgba(124, 108, 255, 0.08), transparent 26%),
    var(--canvas);
}

.topbar {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  width: min(100% - 2.5rem, 72rem);
  margin: 0 auto;
  padding: 1.5rem 0;
}

.topbar__nav {
  display: flex;
  align-items: center;
  gap: 0.7rem;
}

.session-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.55rem 0.85rem;
  color: var(--ink-700);
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 650;
  backdrop-filter: blur(8px);
}

.session-pill__dot {
  width: 0.48rem;
  height: 0.48rem;
  background: #1eb980;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgba(30, 185, 128, 0.14);
}

.signout-button {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.62rem 1rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  box-shadow: 0 6px 16px -12px rgba(20, 25, 43, 0.35);
  transition:
    border-color 0.2s ease,
    color 0.2s ease,
    transform 0.2s ease,
    box-shadow 0.2s ease;
}

.signout-button svg {
  width: 1rem;
  height: 1rem;
}

.signout-button:hover {
  color: var(--accent-strong);
  border-color: rgba(233, 78, 27, 0.35);
  box-shadow: 0 10px 20px -14px rgba(233, 78, 27, 0.45);
  transform: translateY(-1px);
}

.dashboard__main {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 1.25rem;
  width: min(100% - 2.5rem, 72rem);
  margin: 1.6rem auto 0;
  padding-bottom: 1.5rem;
}

/* Welcome card */
.welcome-card {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 2.5rem;
  overflow: hidden;
  padding: clamp(1.7rem, 4vw, 3rem);
  color: #fff;
  background:
    radial-gradient(circle at 90% 18%, rgba(255, 131, 82, 0.3), transparent 30%),
    radial-gradient(circle at 12% 105%, rgba(124, 108, 255, 0.25), transparent 36%),
    linear-gradient(135deg, #19223d 0%, #121a30 60%, #0d1324 100%);
  border-radius: 1.9rem;
  box-shadow: 0 30px 60px -38px rgba(16, 23, 42, 0.75);
}

.welcome-card::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background-image: radial-gradient(rgba(255, 255, 255, 0.1) 1px, transparent 1px);
  background-size: 24px 24px;
  mask-image: linear-gradient(120deg, rgba(0, 0, 0, 0.75), transparent 55%);
}

.welcome-card::after {
  content: '';
  position: absolute;
  top: -5rem;
  right: 8rem;
  z-index: -1;
  width: 15rem;
  height: 15rem;
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 50%;
  box-shadow:
    0 0 0 2.8rem rgba(255, 255, 255, 0.026),
    0 0 0 5.6rem rgba(255, 255, 255, 0.018);
}

.welcome-card__copy {
  position: relative;
  z-index: 1;
  max-width: 39rem;
}

.dashboard-eyebrow {
  color: #ffc09a;
  font-size: 0.75rem;
  font-weight: 750;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.welcome-card h1 {
  margin: 0.6rem 0 0.85rem;
  color: #fff;
  font-family: var(--font-display);
  font-size: clamp(2.15rem, 4.3vw, 3.4rem);
  font-weight: 800;
  line-height: 1.04;
  letter-spacing: -0.05em;
  text-wrap: balance;
}

.welcome-card p {
  max-width: 35rem;
  margin: 0;
  color: rgba(255, 255, 255, 0.67);
  font-size: 0.98rem;
  line-height: 1.7;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  margin-top: 1.4rem;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.42rem 0.75rem;
  color: rgba(255, 255, 255, 0.86);
  background: rgba(255, 255, 255, 0.075);
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 650;
}

.chip svg {
  width: 0.85rem;
  height: 0.85rem;
}

.chip--success {
  color: #b4f5dc;
  background: rgba(62, 207, 154, 0.13);
  border-color: rgba(62, 207, 154, 0.25);
}

.avatar-wrap {
  position: relative;
  z-index: 1;
  flex: none;
}

.avatar-ring {
  width: clamp(6.5rem, 12vw, 8.75rem);
  aspect-ratio: 1;
  padding: 0.32rem;
  background: linear-gradient(140deg, rgba(255, 255, 255, 0.42), rgba(255, 255, 255, 0.05));
  border-radius: 2.1rem;
}

.avatar-ring img,
.avatar-initials {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  object-fit: cover;
  color: #fff;
  background: linear-gradient(145deg, #ffb47c 0%, #ff6b3d 55%, #e54728 100%);
  border-radius: 1.8rem;
  font-family: var(--font-display);
  font-size: clamp(2.1rem, 4vw, 2.9rem);
  font-weight: 800;
  letter-spacing: -0.05em;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

.avatar-status {
  position: absolute;
  right: 0.1rem;
  bottom: 0.15rem;
  width: 1.3rem;
  height: 1.3rem;
  background: #34d399;
  border: 3px solid #17213a;
  border-radius: 50%;
}

/* Panels */
.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.24fr) minmax(0, 0.9fr);
  gap: 1.25rem;
  align-items: stretch;
}

.panel {
  padding: clamp(1.3rem, 2.6vw, 2rem);
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(20, 25, 43, 0.06);
  border-radius: 1.6rem;
  box-shadow:
    0 18px 42px -34px rgba(20, 25, 43, 0.32),
    0 2px 6px rgba(20, 25, 43, 0.03);
}

.panel__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1.15rem;
}

.panel__eyebrow {
  color: var(--accent-strong);
  font-size: 0.7rem;
  font-weight: 750;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}

.panel h2 {
  margin: 0.3rem 0 0;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(1.28rem, 2vw, 1.48rem);
  font-weight: 800;
  line-height: 1.2;
  letter-spacing: -0.035em;
  text-wrap: balance;
}

.protected-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  flex: none;
  padding: 0.38rem 0.65rem;
  color: var(--success);
  background: var(--success-bg);
  border: 1px solid rgba(18, 155, 103, 0.14);
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
  white-space: nowrap;
}

.protected-badge svg {
  width: 0.85rem;
  height: 0.85rem;
}

.details-list {
  margin: 0;
}

.details-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
  padding: 0.9rem 0;
  border-top: 1px solid var(--line);
}

.details-row:first-child {
  border-top: 0;
  padding-top: 0.25rem;
}

.details-row:last-child {
  padding-bottom: 0.1rem;
}

.details-row dt {
  color: var(--muted);
  font-size: 0.83rem;
}

.details-row dd {
  margin: 0;
  color: var(--ink-900);
  font-size: 0.9rem;
  font-weight: 650;
  text-align: right;
}

.details-row__wrap {
  overflow-wrap: anywhere;
}

.provider-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  padding: 0.3rem 0.65rem 0.3rem 0.5rem;
  color: var(--ink-800);
  background: #f8f7f4;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
}

.provider-badge svg {
  width: 1rem;
  height: 1rem;
}

.session-panel {
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #fff 0%, #fbfaf7 100%);
}

.session-list {
  display: grid;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.session-list li {
  display: flex;
  align-items: flex-start;
  gap: 0.8rem;
}

.step-icon {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  flex: none;
  border-radius: 0.65rem;
}

.step-icon svg {
  width: 0.95rem;
  height: 0.95rem;
}

.step-icon--green {
  color: var(--success);
  background: var(--success-bg);
}

.step-icon--coral {
  color: var(--accent-strong);
  background: var(--accent-soft);
}

.step-icon--violet {
  color: #6554e8;
  background: #efedff;
}

.session-list strong {
  display: block;
  margin-bottom: 0.15rem;
  color: var(--ink-900);
  font-size: 0.88rem;
  font-weight: 700;
}

.session-list span:not(.step-icon) {
  display: block;
  color: var(--muted);
  font-size: 0.8rem;
  line-height: 1.5;
}

.session-note {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  margin-top: 1.35rem;
  padding: 0.72rem 0.82rem;
  color: var(--ink-700);
  background: #f7f5ef;
  border: 1px solid var(--line);
  border-radius: 0.9rem;
  font-size: 0.79rem;
  font-weight: 550;
  line-height: 1.4;
}

.session-note svg {
  width: 1.05rem;
  height: 1.05rem;
  flex: none;
  color: var(--success);
}

.secondary-signout {
  width: 100%;
  margin-top: auto;
  padding: 0.82rem 1rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 0.95rem;
  font-size: 0.86rem;
  font-weight: 700;
  transition:
    background-color 0.2s ease,
    border-color 0.2s ease,
    color 0.2s ease;
}

.session-note + .secondary-signout {
  margin-top: 1.1rem;
}

.secondary-signout:hover {
  color: var(--accent-strong);
  background: #fffaf7;
  border-color: rgba(233, 78, 27, 0.35);
}

/* Toolbox teaser */
.toolbox-panel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 2rem;
  background: linear-gradient(115deg, #fff 0%, #fff8f3 100%);
  border-color: rgba(255, 107, 61, 0.14);
}

.toolbox-panel__copy {
  max-width: 39rem;
}

.toolbox-panel p {
  margin: 0.65rem 0 0;
  color: var(--muted);
  font-size: 0.9rem;
  line-height: 1.65;
}

.open-ocr-button {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  margin-top: 1.1rem;
  padding: 0.82rem 1.15rem;
  color: #fff;
  background: linear-gradient(135deg, #ff8a4c 0%, #ff6b3d 46%, #e94e1b 100%);
  border: 0;
  border-radius: 0.95rem;
  font-size: 0.87rem;
  font-weight: 750;
  box-shadow: 0 16px 30px -18px rgba(233, 78, 27, 0.85);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    filter 0.2s ease;
}

.open-ocr-button svg {
  width: 1.05rem;
  height: 1.05rem;
}

.open-ocr-button:hover {
  box-shadow: 0 20px 34px -18px rgba(233, 78, 27, 0.95);
  filter: saturate(1.05);
  transform: translateY(-1px);
}

.tool-visual {
  display: flex;
  align-items: center;
  flex: none;
  gap: 0.65rem;
}

.tool-visual__card {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  width: 7.2rem;
  padding: 0.8rem;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 1.1rem;
  box-shadow: 0 18px 32px -24px rgba(20, 25, 43, 0.45);
  transform: rotate(-2deg);
}

.tool-visual__card--text {
  background: #fffdfb;
  transform: rotate(2deg);
}

.tool-visual__tag {
  align-self: flex-start;
  padding: 0.22rem 0.5rem;
  color: var(--accent-strong);
  background: var(--accent-soft);
  border-radius: 999px;
  font-size: 0.62rem;
  font-weight: 750;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.tool-visual__tag--text {
  color: #6554e8;
  background: #efedff;
  font-size: 0.72rem;
  letter-spacing: 0;
  text-transform: none;
}

.tool-visual__preview {
  display: grid;
  place-items: center;
  height: 3.5rem;
  color: #c7c0b6;
  background: linear-gradient(135deg, #f5f2ec, #ebe7df);
  border-radius: 0.65rem;
}

.tool-visual__preview svg {
  width: 1.6rem;
  height: 1.6rem;
}

.tool-visual__line {
  display: block;
  height: 0.36rem;
  background: #e4dfd6;
  border-radius: 999px;
}

.tool-visual__line--long {
  width: 100%;
}

.tool-visual__line--short {
  width: 62%;
}

.tool-visual__arrow {
  display: grid;
  place-items: center;
  width: 2.1rem;
  height: 2.1rem;
  color: var(--accent-strong);
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 50%;
  box-shadow: 0 8px 18px -14px rgba(20, 25, 43, 0.45);
}

.tool-visual__arrow svg {
  width: 1rem;
  height: 1rem;
}

/* PDF to Word card */
.toolbox-panel--pdf {
  background: linear-gradient(115deg, #fff 0%, #f5f7ff 100%);
  border-color: rgba(79, 108, 255, 0.14);
}

.panel__eyebrow--blue {
  color: #3455c9;
}

.open-pdf-button {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  margin-top: 1.1rem;
  padding: 0.82rem 1.15rem;
  color: #fff;
  background: linear-gradient(135deg, #6f8cff 0%, #4265e8 55%, #2e4bc4 100%);
  border: 0;
  border-radius: 0.95rem;
  font-size: 0.87rem;
  font-weight: 750;
  box-shadow: 0 16px 30px -18px rgba(46, 75, 196, 0.85);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    filter 0.2s ease;
}

.open-pdf-button svg {
  width: 1.05rem;
  height: 1.05rem;
}

.open-pdf-button:hover {
  box-shadow: 0 20px 34px -18px rgba(46, 75, 196, 0.95);
  filter: saturate(1.05);
  transform: translateY(-1px);
}

.tool-visual__tag--pdf {
  color: #c43d3d;
  background: #fff0f0;
}

.tool-visual__tag--word {
  color: #fff;
  background: #2b5bd7;
  font-size: 0.72rem;
  letter-spacing: 0;
  text-transform: none;
}

.tool-visual__preview--pdf {
  color: #e07a7a;
  background: linear-gradient(135deg, #fff4f4, #ffe8e8);
}

.tool-visual__card--word {
  background: #f7faff;
  border-color: #dfe7fb;
}

.tool-visual__arrow--blue {
  color: #3455c9;
}

.dashboard__footer {
  position: relative;
  z-index: 1;
  padding: 0.5rem 1rem 2rem;
  color: var(--muted-light);
  font-size: 0.76rem;
  text-align: center;
}

.dashboard__footer span {
  margin: 0 0.25rem;
}

@media (max-width: 900px) {
  .dashboard-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .toolbox-panel {
    flex-direction: column;
    align-items: flex-start;
    gap: 1.3rem;
  }
}

@media (max-width: 640px) {
  .topbar,
  .dashboard__main {
    width: calc(100% - 2rem);
  }

  .topbar {
    padding: 1.1rem 0;
  }

  .dashboard__main {
    margin-top: 0.9rem;
    gap: 1rem;
  }

  .session-pill {
    display: none;
  }

  .welcome-card {
    flex-direction: column;
    align-items: flex-start;
    gap: 1.5rem;
    padding: 1.6rem 1.3rem 1.5rem;
    border-radius: 1.55rem;
  }

  .welcome-card h1 {
    font-size: 2.05rem;
  }

  .welcome-card p {
    font-size: 0.92rem;
  }

  .avatar-ring {
    width: 5.2rem;
    border-radius: 1.5rem;
  }

  .avatar-ring img,
  .avatar-initials {
    border-radius: 1.25rem;
    font-size: 1.8rem;
  }

  .avatar-status {
    width: 1.05rem;
    height: 1.05rem;
    border-width: 2.5px;
  }

  .panel {
    padding: 1.25rem 1.15rem;
    border-radius: 1.4rem;
  }

  .panel__header {
    flex-wrap: wrap;
    gap: 0.7rem;
  }

  .details-row {
    gap: 0.8rem;
    padding: 0.8rem 0;
  }

  .details-row dt {
    font-size: 0.79rem;
  }

  .details-row dd {
    font-size: 0.85rem;
  }

  .tool-visual {
    align-self: center;
  }

  .open-ocr-button,
  .open-pdf-button {
    width: 100%;
    justify-content: center;
  }

  .dashboard__footer {
    padding-bottom: 1.5rem;
    font-size: 0.7rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  .signout-button,
  .secondary-signout,
  .open-ocr-button,
  .open-pdf-button {
    transition: none;
  }
}
</style>
