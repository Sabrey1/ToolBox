<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ApiError } from '../api/auth'
import {
  OCR_ACCEPT_STRING,
  extractImageToText,
  fetchOcrLanguages,
  validateOcrFile,
} from '../api/tools'
import BrandMark from './BrandMark.vue'

const props = defineProps({
  token: {
    type: String,
    required: true,
  },
})

const emit = defineEmits(['back', 'logout', 'unauthorized'])

const fileInput = ref(null)
const dropzone = ref(null)
const selectedFile = ref(null)
const previewUrl = ref(null)
const fileError = ref('')
const isDragging = ref(false)
const language = ref('auto')
const autoLabel = ref('Auto-detect (all languages)')
const languages = ref([])
const loadingLanguages = ref(true)
const extracting = ref(false)
const result = ref(null)
const error = ref('')
const copyState = ref('idle')

let copyTimer = null

const canExtract = computed(
  () => Boolean(selectedFile.value) && !fileError.value && !extracting.value,
)

const hasText = computed(() => Boolean(result.value?.text))
const characterCount = computed(() => result.value?.text?.length || 0)
const characterLabel = computed(
  () => `${characterCount.value} ${characterCount.value === 1 ? 'character' : 'characters'}`,
)
const wordCount = computed(() => {
  const trimmed = result.value?.text?.trim()
  return trimmed ? trimmed.split(/\s+/).length : 0
})
const wordLabel = computed(
  () => `${wordCount.value} ${wordCount.value === 1 ? 'word' : 'words'}`,
)
const copyButtonLabel = computed(() => {
  if (copyState.value === 'copied') {
    return 'Copied!'
  }
  if (copyState.value === 'error') {
    return 'Copy failed'
  }
  return 'Copy'
})

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) {
    return ''
  }
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function revokePreview() {
  if (previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = null
  }
}

function resetCopyState() {
  copyState.value = 'idle'
  if (copyTimer) {
    clearTimeout(copyTimer)
    copyTimer = null
  }
}

async function loadLanguages() {
  loadingLanguages.value = true
  try {
    const data = await fetchOcrLanguages(props.token)
    if (typeof data?.auto === 'string' && data.auto.trim()) {
      autoLabel.value = data.auto
    }
    if (Array.isArray(data?.languages)) {
      languages.value = data.languages.filter(
        (item) =>
          item &&
          typeof item.code === 'string' &&
          typeof item.label === 'string',
      )
    }
  } catch (caught) {
    if (caught instanceof ApiError && caught.status === 401) {
      emit('unauthorized')
      return
    }
    // Keep Auto-detect available even if the list request fails.
  } finally {
    loadingLanguages.value = false
  }
}

function applyFile(file) {
  if (!file) {
    return
  }
  const validationError = validateOcrFile(file)
  revokePreview()
  selectedFile.value = null
  result.value = null
  error.value = ''
  resetCopyState()

  if (validationError) {
    fileError.value = validationError
    return
  }

  fileError.value = ''
  selectedFile.value = file
  previewUrl.value = URL.createObjectURL(file)
}

function openPicker() {
  if (extracting.value) {
    return
  }
  fileInput.value?.click()
}

function onFileChange(event) {
  const file = event.target.files?.[0]
  applyFile(file)
  event.target.value = ''
}

function onDrop(event) {
  isDragging.value = false
  if (extracting.value) {
    return
  }
  const file = event.dataTransfer?.files?.[0]
  applyFile(file)
}

function onDragLeave(event) {
  if (!event.relatedTarget || !dropzone.value?.contains(event.relatedTarget)) {
    isDragging.value = false
  }
}

function clearAll() {
  if (extracting.value) {
    return
  }
  revokePreview()
  selectedFile.value = null
  fileError.value = ''
  result.value = null
  error.value = ''
  resetCopyState()
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

async function extract() {
  if (!canExtract.value || !selectedFile.value) {
    return
  }
  extracting.value = true
  error.value = ''
  result.value = null
  resetCopyState()
  try {
    const data = await extractImageToText({
      token: props.token,
      file: selectedFile.value,
      language: language.value,
    })
    if (!data || typeof data.text !== 'string') {
      throw new ApiError('The server returned an unexpected OCR response.', 0)
    }
    result.value = data
  } catch (caught) {
    if (caught instanceof ApiError && caught.status === 401) {
      emit('unauthorized')
      return
    }
    error.value =
      caught instanceof ApiError
        ? caught.message
        : 'Could not extract text from this image. Please try again.'
  } finally {
    extracting.value = false
  }
}

function fallbackCopy(text) {
  const area = document.createElement('textarea')
  area.value = text
  area.setAttribute('readonly', '')
  area.style.position = 'fixed'
  area.style.top = '-9999px'
  document.body.appendChild(area)
  area.select()
  let copied = false
  try {
    copied = typeof document.execCommand === 'function' && document.execCommand('copy')
  } catch {
    copied = false
  }
  area.remove()
  return copied
}

async function copyResult() {
  const text = result.value?.text
  if (!text) {
    return
  }
  let copied = false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      copied = true
    } else {
      copied = fallbackCopy(text)
    }
  } catch {
    copied = false
  }

  copyState.value = copied ? 'copied' : 'error'
  if (copied) {
    if (copyTimer) {
      clearTimeout(copyTimer)
    }
    copyTimer = setTimeout(() => {
      copyState.value = 'idle'
      copyTimer = null
    }, 2000)
  }
}

function downloadResult() {
  const text = result.value?.text
  if (!text) {
    return
  }
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  const baseName =
    (selectedFile.value?.name || 'image').replace(/\.[^.]+$/, '') || 'image'
  anchor.href = url
  anchor.download = `${baseName}-text.txt`
  anchor.style.display = 'none'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

onMounted(() => {
  loadLanguages()
})

onBeforeUnmount(() => {
  revokePreview()
  if (copyTimer) {
    clearTimeout(copyTimer)
    copyTimer = null
  }
})
</script>

<template>
  <div class="ocr-view">
    <header class="ocr-topbar">
      <BrandMark tone="dark" />
      <nav class="ocr-topbar__nav" aria-label="Image to Text navigation">
        <button type="button" class="back-button" @click="emit('back')">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M11.5 4.5 6 10l5.5 5.5M6.3 10h9.2" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          Back to dashboard
        </button>
        <button type="button" class="tool-signout-button" @click="emit('logout')">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
            <path d="M8 3.5H5.2A1.7 1.7 0 0 0 3.5 5.2v9.6a1.7 1.7 0 0 0 1.7 1.7H8" stroke-linecap="round" />
            <path d="M12.5 6.2 16.3 10l-3.8 3.8M16 10H8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          Sign out
        </button>
      </nav>
    </header>

    <main class="ocr-main">
      <div class="ocr-intro">
        <span class="ocr-eyebrow">Free local OCR tool</span>
        <h1 id="ocr-heading">Turn images into editable text.</h1>
        <p>
          Upload a screenshot, receipt, sign, or scanned page. ToolBox reads
          printed text locally in 17 languages, with a dedicated high-accuracy
          engine for Khmer — no cloud upload, no API keys.
        </p>
      </div>

      <div class="ocr-layout">
        <section class="ocr-panel upload-panel" aria-labelledby="ocr-upload-heading">
          <div class="ocr-panel__header">
            <span class="step-number" aria-hidden="true">1</span>
            <div>
              <h2 id="ocr-upload-heading">Choose an image</h2>
              <p>Clear, straight, well-lit images work best.</p>
            </div>
          </div>

          <input
            ref="fileInput"
            class="sr-only"
            type="file"
            :accept="OCR_ACCEPT_STRING"
            :disabled="extracting"
            aria-label="Choose an image to extract text from"
            @change="onFileChange"
          />

          <div
            ref="dropzone"
            class="ocr-dropzone"
            :class="{
              'is-dragging': isDragging,
              'has-file': Boolean(previewUrl),
              'has-error': Boolean(fileError),
              'is-disabled': extracting,
            }"
            role="button"
            :tabindex="extracting ? -1 : 0"
            :aria-disabled="extracting ? 'true' : 'false'"
            :aria-label="previewUrl ? 'Change selected image' : 'Upload an image for OCR'"
            @click="openPicker"
            @keydown.enter.prevent="openPicker"
            @keydown.space.prevent="openPicker"
            @dragenter.prevent="isDragging = true"
            @dragover.prevent="isDragging = true"
            @dragleave.prevent="onDragLeave"
            @drop.prevent="onDrop"
          >
            <template v-if="previewUrl">
              <div class="preview-shell">
                <img class="ocr-preview" :src="previewUrl" alt="Selected image preview" />
                <span class="preview-change">Click to choose another image</span>
              </div>
            </template>
            <template v-else>
              <span class="dropzone-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                  <rect x="3.5" y="4.5" width="17" height="15" rx="3" />
                  <circle cx="8.5" cy="9.3" r="1.4" fill="currentColor" stroke="none" />
                  <path d="m5.5 16.5 4.2-4.2 3.2 3.2 2.2-2.2 3.4 3.4" stroke-linecap="round" stroke-linejoin="round" />
                  <path d="M17 3v4M15 5h4" stroke-linecap="round" />
                </svg>
              </span>
              <strong>Drop an image here, or browse</strong>
              <span>PNG, JPG, WebP, BMP or TIFF · up to 10 MB</span>
            </template>
          </div>

          <p v-if="fileError" class="ocr-file-error" role="alert">{{ fileError }}</p>

          <div v-if="selectedFile" class="file-meta">
            <div class="file-meta__copy">
              <strong>{{ selectedFile.name }}</strong>
              <span>{{ formatFileSize(selectedFile.size) }}</span>
            </div>
            <button
              type="button"
              class="remove-file-button"
              :disabled="extracting"
              @click="clearAll"
            >
              Remove image
            </button>
          </div>

          <div class="language-field">
            <label for="ocr-language">Text language</label>
            <div class="select-wrap">
              <select id="ocr-language" v-model="language" :disabled="extracting || loadingLanguages">
                <option value="auto">{{ autoLabel }}</option>
                <option v-for="item in languages" :key="item.code" :value="item.code">
                  {{ item.label }}
                </option>
              </select>
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path d="m5.5 7.5 4.5 4.5 4.5-4.5" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </div>
            <p>Auto-detect reads mixed-language images. Pick one language to narrow the result.</p>
            <p class="khmer-note">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
                <path d="m10 2.8 2.2 4.5 5 .7-3.6 3.5.9 5-4.5-2.4-4.5 2.4.9-5L2.8 8l5-.7z" stroke-linejoin="round" />
              </svg>
              <span>
                <strong>Khmer upgrade:</strong> Khmer and Khmer + English use the dedicated Chakkhu OCR model for much better accuracy.
              </span>
            </p>
          </div>

          <button
            type="button"
            class="extract-button"
            :disabled="!canExtract"
            @click="extract"
          >
            <span v-if="extracting" class="spinner" aria-hidden="true"></span>
            <svg v-else viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
              <path d="M4 5.5h12M4 10h8M4 14.5h6" stroke-linecap="round" />
              <path d="m14 12.5 1.2 2.2 2.3.3-1.7 1.6.4 2.3-2.2-1.1-2.1 1.1.4-2.3-1.7-1.6 2.3-.3z" fill="currentColor" stroke="none" />
            </svg>
            {{ extracting ? 'Reading image…' : 'Extract text' }}
          </button>
        </section>

        <section class="ocr-panel result-panel" aria-labelledby="ocr-result-heading">
          <div class="ocr-panel__header">
            <span class="step-number" aria-hidden="true">2</span>
            <div>
              <h2 id="ocr-result-heading">Get your text</h2>
              <p>Review, copy, or download the extracted text.</p>
            </div>
          </div>

          <div v-if="extracting" class="ocr-result-loading" role="status" aria-live="polite">
            <div class="result-skeleton" aria-hidden="true">
              <span></span>
              <span></span>
              <span></span>
              <span></span>
              <span></span>
            </div>
            <div class="loading-caption">
              <span class="spinner" aria-hidden="true"></span>
              <span>Reading your image…</span>
            </div>
          </div>

          <div v-else-if="error" class="ocr-result-error" role="alert">
            <span class="error-icon" aria-hidden="true">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                <circle cx="10" cy="10" r="7.2" />
                <path d="M10 6.2v4.6M10 13.7v.2" stroke-linecap="round" />
              </svg>
            </span>
            <div>
              <strong>We couldn’t read that image.</strong>
              <p>{{ error }}</p>
            </div>
          </div>

          <div v-else-if="result" class="ocr-result">
            <div class="result-meta">
              <span class="meta-chip meta-chip--accent">{{ result.language_label }}</span>
              <span class="meta-chip">{{ characterLabel }}</span>
              <span class="meta-chip">{{ wordLabel }}</span>
              <span class="meta-chip">{{ result.processing_ms }} ms</span>
              <span v-if="result.image" class="meta-chip">
                {{ result.image.width }} × {{ result.image.height }} px
              </span>
            </div>

            <template v-if="hasText">
              <textarea
                class="ocr-result-text"
                :value="result.text"
                readonly
                rows="13"
                aria-label="Extracted text"
              ></textarea>
              <p class="result-hint">Select any part of the text to edit or copy it manually.</p>
            </template>

            <div v-else class="ocr-no-text">
              <span class="empty-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                  <path d="M5 4.5h10l4 4v11H5z" stroke-linejoin="round" />
                  <path d="M15 4.5v4h4M8 15.5h7" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <strong>No readable text found.</strong>
              <p>Try a sharper, larger, or higher-contrast image, or choose a specific language.</p>
            </div>

            <div class="result-actions">
              <button
                type="button"
                class="action-button copy-button"
                :class="{ 'is-copied': copyState === 'copied' }"
                :disabled="!hasText || extracting"
                @click="copyResult"
              >
                <svg v-if="copyState !== 'copied'" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
                  <rect x="7" y="7" width="9" height="9.5" rx="2" />
                  <path d="M13 7V5.4A1.9 1.9 0 0 0 11.1 3.5H5.9A1.9 1.9 0 0 0 4 5.4v7.2a1.9 1.9 0 0 0 1.9 1.9H7" stroke-linecap="round" />
                </svg>
                <svg v-else viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path d="m4.5 10.3 3.4 3.4 7.6-8" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                {{ copyButtonLabel }}
              </button>
              <button
                type="button"
                class="action-button download-button"
                :disabled="!hasText || extracting"
                @click="downloadResult"
              >
                <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
                  <path d="M10 3.5v9.2M6.5 9.5l3.5 3.5 3.5-3.5M4 16.5h12" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                Download .txt
              </button>
              <button
                type="button"
                class="action-button action-button--ghost new-image-button"
                :disabled="extracting"
                @click="clearAll"
              >
                New image
              </button>
            </div>
          </div>

          <div v-else class="ocr-empty">
            <span class="empty-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                <rect x="3.5" y="4.5" width="17" height="15" rx="3" />
                <path d="M7.5 9h5M7.5 12.5h9M7.5 16h6" stroke-linecap="round" />
                <path d="M17 3v4M15 5h4" stroke-linecap="round" />
              </svg>
            </span>
            <strong>Your extracted text will appear here.</strong>
            <p>Choose an image and press <span>Extract text</span> to get started.</p>
          </div>
        </section>
      </div>

      <p class="ocr-footnote">
        Your image is processed on this machine and is not saved by ToolBox.
      </p>
    </main>
  </div>
</template>

<style scoped>
.ocr-view {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background:
    radial-gradient(circle at 90% -4%, rgba(255, 107, 61, 0.14), transparent 32%),
    radial-gradient(circle at 4% 55%, rgba(124, 108, 255, 0.08), transparent 26%),
    var(--canvas);
}

.ocr-topbar {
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

.ocr-topbar__nav {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.back-button,
.tool-signout-button {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.62rem 1rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  transition:
    border-color 0.2s ease,
    color 0.2s ease,
    transform 0.2s ease,
    box-shadow 0.2s ease;
}

.back-button svg,
.tool-signout-button svg {
  width: 1rem;
  height: 1rem;
}

.back-button {
  color: var(--ink-900);
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid var(--line);
  backdrop-filter: blur(8px);
}

.back-button:hover {
  border-color: var(--line-strong);
  transform: translateY(-1px);
}

.tool-signout-button {
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  box-shadow: 0 6px 16px -12px rgba(20, 25, 43, 0.35);
}

.tool-signout-button:hover {
  color: var(--accent-strong);
  border-color: rgba(233, 78, 27, 0.35);
  box-shadow: 0 10px 20px -14px rgba(233, 78, 27, 0.45);
  transform: translateY(-1px);
}

.ocr-main {
  position: relative;
  z-index: 1;
  width: min(100% - 2.5rem, 72rem);
  margin: 1.4rem auto 0;
  padding-bottom: 1.5rem;
}

.ocr-intro {
  max-width: 44rem;
  margin-bottom: 1.7rem;
}

.ocr-eyebrow {
  color: var(--accent-strong);
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.ocr-intro h1 {
  margin: 0.5rem 0 0.75rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(2.1rem, 4.3vw, 3.25rem);
  font-weight: 800;
  line-height: 1.05;
  letter-spacing: -0.05em;
  text-wrap: balance;
}

.ocr-intro p {
  max-width: 40rem;
  margin: 0;
  color: var(--muted);
  font-size: 0.98rem;
  line-height: 1.7;
}

.ocr-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.94fr) minmax(0, 1.06fr);
  gap: 1.25rem;
  align-items: start;
}

.ocr-panel {
  padding: clamp(1.3rem, 2.6vw, 2rem);
  background: rgba(255, 255, 255, 0.93);
  border: 1px solid rgba(20, 25, 43, 0.06);
  border-radius: 1.6rem;
  box-shadow:
    0 18px 42px -34px rgba(20, 25, 43, 0.32),
    0 2px 6px rgba(20, 25, 43, 0.03);
}

.ocr-panel__header {
  display: flex;
  align-items: flex-start;
  gap: 0.8rem;
  margin-bottom: 1.2rem;
}

.step-number {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  flex: none;
  color: #fff;
  background: linear-gradient(140deg, #ff9a5c 0%, #ff6b3d 50%, #ef4d2b 100%);
  border-radius: 0.7rem;
  font-family: var(--font-display);
  font-size: 0.88rem;
  font-weight: 800;
  box-shadow: 0 8px 16px -10px rgba(239, 77, 43, 0.8);
}

.ocr-panel h2 {
  margin: 0.05rem 0 0.18rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: 1.28rem;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.ocr-panel__header p {
  margin: 0;
  color: var(--muted);
  font-size: 0.83rem;
  line-height: 1.5;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* Dropzone */
.ocr-dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  min-height: 15rem;
  padding: 1.3rem;
  color: var(--muted);
  background:
    radial-gradient(circle at 50% 20%, rgba(255, 107, 61, 0.08), transparent 45%),
    var(--surface-soft);
  border: 1.5px dashed var(--line-strong);
  border-radius: 1.25rem;
  text-align: center;
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.ocr-dropzone:hover,
.ocr-dropzone:focus-visible,
.ocr-dropzone.is-dragging {
  border-color: var(--accent);
  background-color: var(--accent-soft);
  box-shadow: 0 0 0 4px rgba(255, 107, 61, 0.1);
  outline: none;
}

.ocr-dropzone.is-dragging {
  transform: scale(1.005);
}

.ocr-dropzone.has-error {
  border-color: var(--danger-border);
  background-color: var(--danger-bg);
}

.ocr-dropzone.is-disabled {
  cursor: wait;
  opacity: 0.7;
}

.dropzone-icon {
  display: grid;
  place-items: center;
  width: 3.4rem;
  height: 3.4rem;
  margin-bottom: 0.25rem;
  color: var(--accent-strong);
  background: #fff;
  border: 1px solid rgba(255, 107, 61, 0.18);
  border-radius: 1.1rem;
  box-shadow: 0 12px 24px -16px rgba(233, 78, 27, 0.45);
}

.dropzone-icon svg {
  width: 1.6rem;
  height: 1.6rem;
}

.ocr-dropzone strong {
  color: var(--ink-900);
  font-size: 0.95rem;
  font-weight: 700;
}

.ocr-dropzone > span:last-child {
  font-size: 0.79rem;
  color: var(--muted);
}

.ocr-dropzone.has-file {
  padding: 0.7rem;
  border-style: solid;
  background: #f8f6f1;
  cursor: pointer;
}

.preview-shell {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  overflow: hidden;
  background:
    linear-gradient(45deg, #f1eee8 25%, transparent 25%),
    linear-gradient(-45deg, #f1eee8 25%, transparent 25%),
    linear-gradient(45deg, transparent 75%, #f1eee8 75%),
    linear-gradient(-45deg, transparent 75%, #f1eee8 75%);
  background-size: 18px 18px;
  background-position:
    0 0,
    0 9px,
    9px -9px,
    -9px 0;
  border-radius: 0.95rem;
}

.ocr-preview {
  display: block;
  width: 100%;
  max-height: 17rem;
  object-fit: contain;
}

.preview-change {
  position: absolute;
  right: 0.65rem;
  bottom: 0.65rem;
  padding: 0.4rem 0.7rem;
  color: var(--ink-900);
  background: rgba(255, 255, 255, 0.94);
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  box-shadow: 0 8px 18px -12px rgba(20, 25, 43, 0.4);
}

.ocr-file-error {
  margin: 0.75rem 0 0;
  padding: 0.7rem 0.85rem;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
  border-radius: 0.85rem;
  font-size: 0.82rem;
  font-weight: 550;
  line-height: 1.45;
}

.file-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: 0.85rem;
  padding: 0.7rem 0.85rem;
  background: #faf8f4;
  border: 1px solid var(--line);
  border-radius: 0.9rem;
}

.file-meta__copy {
  display: flex;
  flex-direction: column;
  gap: 0.12rem;
  min-width: 0;
}

.file-meta__copy strong {
  overflow: hidden;
  color: var(--ink-900);
  font-size: 0.83rem;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-meta__copy span {
  color: var(--muted);
  font-size: 0.74rem;
}

.remove-file-button {
  flex: none;
  padding: 0.38rem 0.7rem;
  color: var(--ink-700);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 700;
  transition:
    color 0.2s ease,
    border-color 0.2s ease;
}

.remove-file-button:hover:not(:disabled) {
  color: var(--accent-strong);
  border-color: rgba(233, 78, 27, 0.35);
}

.remove-file-button:disabled {
  opacity: 0.5;
}

/* Language + extract */
.language-field {
  margin-top: 1.15rem;
}

.language-field label {
  display: block;
  margin-bottom: 0.42rem;
  color: var(--ink-800);
  font-size: 0.82rem;
  font-weight: 700;
}

.select-wrap {
  position: relative;
}

.select-wrap select {
  width: 100%;
  appearance: none;
  padding: 0.78rem 2.4rem 0.78rem 0.9rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 0.9rem;
  font: inherit;
  font-size: 0.86rem;
  font-weight: 600;
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease;
}

.select-wrap select:hover:not(:disabled) {
  border-color: var(--ink-700);
}

.select-wrap select:focus-visible {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(255, 107, 61, 0.14);
}

.select-wrap select:disabled {
  cursor: wait;
  opacity: 0.65;
}

.select-wrap > svg {
  position: absolute;
  top: 50%;
  right: 0.9rem;
  width: 1rem;
  height: 1rem;
  color: var(--muted);
  pointer-events: none;
  transform: translateY(-50%);
}

.language-field > p {
  margin: 0.45rem 0 0;
  color: var(--muted);
  font-size: 0.76rem;
  line-height: 1.5;
}

.language-field > .khmer-note {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 0.55rem;
  padding: 0.62rem 0.72rem;
  color: #3d548f;
  background: #f3f6ff;
  border: 1px solid rgba(79, 108, 255, 0.16);
  border-radius: 0.85rem;
  font-size: 0.74rem;
  line-height: 1.5;
}

.khmer-note svg {
  width: 1rem;
  height: 1rem;
  flex: none;
  margin-top: 0.1rem;
  color: #4265e8;
}

.khmer-note strong {
  color: #2f4ecb;
  font-weight: 750;
}

.extract-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  width: 100%;
  margin-top: 1.2rem;
  padding: 0.9rem 1.1rem;
  color: #fff;
  background: linear-gradient(135deg, #ff8a4c 0%, #ff6b3d 46%, #e94e1b 100%);
  border: 0;
  border-radius: 0.95rem;
  font-size: 0.92rem;
  font-weight: 750;
  box-shadow: 0 16px 30px -18px rgba(233, 78, 27, 0.85);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    filter 0.2s ease;
}

.extract-button svg {
  width: 1.05rem;
  height: 1.05rem;
}

.extract-button:hover:not(:disabled) {
  box-shadow: 0 20px 34px -18px rgba(233, 78, 27, 0.95);
  filter: saturate(1.05);
  transform: translateY(-1px);
}

.extract-button:disabled {
  color: #fff;
  background: #d8d2c7;
  box-shadow: none;
  cursor: not-allowed;
}

.extract-button .spinner {
  border-color: rgba(255, 255, 255, 0.35);
  border-top-color: #fff;
}

/* Result panel */
.result-panel {
  min-height: 29rem;
  display: flex;
  flex-direction: column;
}

.ocr-empty,
.ocr-no-text,
.ocr-result-loading,
.ocr-result-error {
  flex: 1;
}

.ocr-empty,
.ocr-no-text {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 2rem 1.2rem;
  text-align: center;
  background:
    radial-gradient(circle at 50% 32%, rgba(124, 108, 255, 0.07), transparent 45%),
    var(--surface-soft);
  border: 1px solid var(--line);
  border-radius: 1.2rem;
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 3.5rem;
  height: 3.5rem;
  margin-bottom: 0.35rem;
  color: var(--ink-700);
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 1.1rem;
  box-shadow: 0 14px 28px -20px rgba(20, 25, 43, 0.45);
}

.empty-icon svg {
  width: 1.65rem;
  height: 1.65rem;
}

.ocr-empty strong,
.ocr-no-text strong {
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 1.02rem;
  font-weight: 750;
  letter-spacing: -0.02em;
}

.ocr-empty p,
.ocr-no-text p {
  max-width: 21rem;
  margin: 0;
  color: var(--muted);
  font-size: 0.82rem;
  line-height: 1.6;
}

.ocr-empty p span {
  color: var(--ink-800);
  font-weight: 700;
}

.ocr-result-loading {
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
  padding: 1.2rem;
  background: var(--surface-soft);
  border: 1px solid var(--line);
  border-radius: 1.2rem;
}

.result-skeleton {
  display: grid;
  gap: 0.7rem;
}

.result-skeleton span {
  height: 0.72rem;
  background: linear-gradient(90deg, #ebe7df 0%, #f7f5f0 50%, #ebe7df 100%);
  background-size: 200% 100%;
  border-radius: 999px;
  animation: shimmer 1.4s ease-in-out infinite;
}

.result-skeleton span:nth-child(2) {
  width: 86%;
}

.result-skeleton span:nth-child(3) {
  width: 94%;
}

.result-skeleton span:nth-child(4) {
  width: 68%;
}

.result-skeleton span:nth-child(5) {
  width: 78%;
}

.loading-caption {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  color: var(--ink-700);
  font-size: 0.85rem;
  font-weight: 650;
}

.ocr-result-error {
  display: flex;
  align-items: flex-start;
  gap: 0.8rem;
  padding: 1rem;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
  border-radius: 1.1rem;
}

.error-icon {
  flex: none;
  margin-top: 0.1rem;
}

.error-icon svg {
  width: 1.3rem;
  height: 1.3rem;
}

.ocr-result-error strong {
  display: block;
  font-size: 0.9rem;
  font-weight: 750;
}

.ocr-result-error p {
  margin: 0.25rem 0 0;
  font-size: 0.83rem;
  line-height: 1.5;
}

.ocr-result {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.85rem;
}

.result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.42rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  padding: 0.36rem 0.62rem;
  color: var(--ink-700);
  background: #f7f5f0;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 650;
  white-space: nowrap;
}

.meta-chip--accent {
  color: var(--accent-strong);
  background: var(--accent-soft);
  border-color: rgba(255, 107, 61, 0.18);
}

.ocr-result-text {
  width: 100%;
  min-height: 17rem;
  padding: 1rem;
  color: var(--ink-900);
  background: #fbfaf7;
  border: 1px solid var(--line);
  border-radius: 1rem;
  font-family: var(--font-sans);
  font-size: 0.9rem;
  line-height: 1.7;
  resize: vertical;
}

.ocr-result-text:focus-visible {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(255, 107, 61, 0.12);
}

.result-hint {
  margin: -0.25rem 0 0;
  color: var(--muted-light);
  font-size: 0.74rem;
}

.result-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  margin-top: auto;
  padding-top: 0.2rem;
}

.action-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  flex: 1 1 auto;
  padding: 0.72rem 0.9rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 0.9rem;
  font-size: 0.82rem;
  font-weight: 700;
  transition:
    color 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease,
    transform 0.2s ease;
}

.action-button svg {
  width: 0.95rem;
  height: 0.95rem;
}

.action-button:hover:not(:disabled) {
  border-color: var(--ink-700);
  transform: translateY(-1px);
}

.action-button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.action-button.is-copied {
  color: var(--success);
  background: var(--success-bg);
  border-color: rgba(18, 155, 103, 0.24);
}

.action-button--ghost {
  color: var(--accent-strong);
  background: var(--accent-soft);
  border-color: rgba(255, 107, 61, 0.2);
}

.action-button--ghost:hover:not(:disabled) {
  border-color: rgba(233, 78, 27, 0.45);
}

.ocr-footnote {
  margin: 1.5rem 0 0;
  color: var(--muted-light);
  font-size: 0.76rem;
  text-align: center;
}

@keyframes shimmer {
  from {
    background-position: 200% 0;
  }
  to {
    background-position: -200% 0;
  }
}

@media (max-width: 900px) {
  .ocr-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .result-panel {
    min-height: 0;
  }
}

@media (max-width: 640px) {
  .ocr-topbar,
  .ocr-main {
    width: calc(100% - 2rem);
  }

  .ocr-topbar {
    padding: 1.05rem 0;
    gap: 0.5rem;
  }

  .ocr-topbar__nav {
    gap: 0.4rem;
  }

  .back-button,
  .tool-signout-button {
    padding: 0.52rem 0.72rem;
    font-size: 0.74rem;
  }

  .back-button svg,
  .tool-signout-button svg {
    display: none;
  }

  .ocr-main {
    margin-top: 0.9rem;
  }

  .ocr-intro {
    margin-bottom: 1.2rem;
  }

  .ocr-intro h1 {
    font-size: 2.05rem;
  }

  .ocr-intro p {
    font-size: 0.9rem;
  }

  .ocr-panel {
    padding: 1.2rem 1.05rem;
    border-radius: 1.4rem;
  }

  .ocr-dropzone {
    min-height: 12.5rem;
  }

  .result-actions {
    flex-direction: column;
  }

  .action-button {
    width: 100%;
    flex: none;
  }

  .ocr-result-text {
    min-height: 14rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  .result-skeleton span {
    animation: none;
  }

  .back-button,
  .tool-signout-button,
  .remove-file-button,
  .extract-button,
  .action-button {
    transition: none;
  }
}
</style>
