<script setup>
import { onMounted, ref } from 'vue'
import AppHeader from './components/AppHeader.vue'
import HomeView from './components/HomeView.vue'
import ImageToTextView from './components/ImageToTextView.vue'
import PdfToWordView from './components/PdfToWordView.vue'
import { useAuth } from './composables/useAuth'

const {
  token,
  status,
  user,
  isAuthenticated,
  restoreSession,
  logout,
} = useAuth()

const activeView = ref('home')

onMounted(() => {
  if (status.value === 'restoring') {
    restoreSession()
  }
})

function selectTool(tool) {
  activeView.value = tool
}

function handleLogout() {
  logout()
}
</script>

<template>
  <div class="app-shell">
    <AppHeader
      :user="isAuthenticated ? user : null"
      :restoring="status === 'restoring'"
      @select-tool="selectTool"
      @logout="handleLogout"
    />

    <main class="app-main">
      <HomeView
        v-if="activeView === 'home'"
        @open-tool="selectTool"
      />
      <ImageToTextView
        v-else-if="activeView === 'image-to-text'"
        :token="isAuthenticated ? token : ''"
      />
      <PdfToWordView
        v-else-if="activeView === 'pdf-to-word'"
        :token="isAuthenticated ? token : ''"
      />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  position: relative;
  min-height: 100vh;
  overflow-x: hidden;
  background:
    radial-gradient(circle at 90% -4%, rgba(255, 107, 61, 0.14), transparent 32%),
    radial-gradient(circle at 4% 55%, rgba(124, 108, 255, 0.08), transparent 26%),
    var(--canvas);
}

.app-main {
  position: relative;
  z-index: 1;
}
</style>
