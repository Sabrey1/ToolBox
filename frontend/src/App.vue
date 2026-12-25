<script setup>
import { onMounted, ref } from 'vue'
import BrandMark from './components/BrandMark.vue'
import DashboardView from './components/DashboardView.vue'
import ImageToTextView from './components/ImageToTextView.vue'
import LoginView from './components/LoginView.vue'
import PdfToWordView from './components/PdfToWordView.vue'
import { useAuth } from './composables/useAuth'

const {
  token,
  status,
  user,
  error,
  isAuthenticated,
  restoreSession,
  loginWithGoogle,
  logout,
  expireSession,
} = useAuth()

const activeView = ref('dashboard')

onMounted(() => {
  if (status.value === 'restoring') {
    restoreSession()
  }
})

function handleCredential(credential) {
  return loginWithGoogle(credential)
}

function openImageToText() {
  activeView.value = 'image-to-text'
}

function openPdfToWord() {
  activeView.value = 'pdf-to-word'
}

function backToDashboard() {
  activeView.value = 'dashboard'
}

function handleLogout() {
  activeView.value = 'dashboard'
  logout()
}

function handleSessionExpired() {
  activeView.value = 'dashboard'
  expireSession()
}
</script>

<template>
  <div class="app-root">
    <div
      v-if="status === 'restoring'"
      class="session-loader"
      role="status"
      aria-live="polite"
    >
      <BrandMark tone="dark" />
      <div class="session-loader__status">
        <span class="spinner" aria-hidden="true"></span>
        <span>Restoring your session…</span>
      </div>
    </div>

    <DashboardView
      v-else-if="isAuthenticated && activeView === 'dashboard'"
      :user="user"
      @logout="handleLogout"
      @open-image-to-text="openImageToText"
      @open-pdf-to-word="openPdfToWord"
    />

    <ImageToTextView
      v-else-if="isAuthenticated && activeView === 'image-to-text'"
      :token="token"
      @back="backToDashboard"
      @logout="handleLogout"
      @unauthorized="handleSessionExpired"
    />

    <PdfToWordView
      v-else-if="isAuthenticated"
      :token="token"
      @back="backToDashboard"
      @logout="handleLogout"
      @unauthorized="handleSessionExpired"
    />

    <LoginView
      v-else
      :authenticating="status === 'authenticating'"
      :error="error"
      @credential="handleCredential"
    />
  </div>
</template>

<style scoped>
.app-root {
  min-height: 100vh;
}

.session-loader {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1.4rem;
  min-height: 100vh;
  padding: 2rem;
  background:
    radial-gradient(circle at 50% 20%, rgba(255, 107, 61, 0.12), transparent 32%),
    var(--canvas);
}

.session-loader__status {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  color: var(--muted);
  font-size: 0.9rem;
  font-weight: 600;
}
</style>
