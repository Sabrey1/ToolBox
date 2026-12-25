<script setup>
import { computed, ref } from 'vue'
import { ApiError } from '../api/auth'
import {
  PDF_ACCEPT_STRING,
  convertPdfToWord,
  validatePdfFile,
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
const fileError = ref('')
const isDragging = ref(false)
const converting = ref(false)
const result = ref(null)
const error = ref('')

const canConvert = computed(
  () => Boolean(selectedFile.value) && !fileError.value && !converting.value,
)
const resultSize = computed(() => formatFileSize(result.value?.blob?.size || 0))
const resultPages = computed(() => {
  const pages = result.value?.pages
  if (pages === null || pages === undefined) {
    return ''
  }
  return `${pages} ${pages === 1 ? 'page' : 'pages'}`
})
const resultTime = computed(() => {
  const time = result.value?.processingMs
  return time === null || time === undefined ? '' : `${time} ms`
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

function applyFile(file) {
  if (!file) {
    return
  }
  const validationError = validatePdfFile(file)
  result.value = null
  error.value = ''

  if (validationError) {
    selectedFile.value = null
    fileError.value = validationError
    return
  }

  fileError.value = ''
  selectedFile.value = file
}

function openPicker() {
  if (converting.value) {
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
  if (converting.value) {
    return
  }
  applyFile(event.dataTransfer?.files?.[0])
}

function onDragLeave(event) {
  if (!event.relatedTarget || !dropzone.value?.contains(event.relatedTarget)) {
    isDragging.value = false
  }
}

function clearAll() {
  if (converting.value) {
    return
  }
  selectedFile.value = null
  fileError.value = ''
  result.value = null
  error.value = ''
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

async function convert() {
  if (!canConvert.value || !selectedFile.value) {
    return
  }
  converting.value = true
  error.value = ''
  result.value = null
  try {
    const data = await convertPdfToWord({
      token: props.token,
      file: selectedFile.value,
    })
    if (!data?.blob) {
      throw new ApiError('The server returned an unexpected conversion response.', 0)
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
        : 'Could not convert this PDF. Please try again.'
  } finally {
    converting.value = false
  }
}

function downloadWord() {
  const current = result.value
  if (!current?.blob) {
    return
  }
  const url = URL.createObjectURL(current.blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = current.filename || 'converted.docx'
  anchor.style.display = 'none'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
</script>

<template>
  <div class="pdf-view">
    <header class="pdf-topbar">
      <BrandMark tone="dark" />
      <nav class="pdf-topbar__nav" aria-label="PDF to Word navigation">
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

    <main class="pdf-main">
      <div class="pdf-intro">
        <span class="pdf-eyebrow">PDF to Word converter</span>
        <h1 id="pdf-heading">Convert PDFs into editable Word files.</h1>
        <p>
          Upload a text-based PDF and download an editable <strong>.docx</strong>
          that keeps paragraphs, images, tables, and layout close to the original.
        </p>
      </div>

      <div class="pdf-layout">
        <section class="pdf-panel upload-panel" aria-labelledby="pdf-upload-heading">
          <div class="pdf-panel__header">
            <span class="step-number" aria-hidden="true">1</span>
            <div>
              <h2 id="pdf-upload-heading">Choose a PDF</h2>
              <p>Text-based PDFs up to 20 MB and 50 pages.</p>
            </div>
          </div>

          <input
            ref="fileInput"
            class="sr-only"
            type="file"
            :accept="PDF_ACCEPT_STRING"
            :disabled="converting"
            aria-label="Choose a PDF to convert to Word"
            @change="onFileChange"
          />

          <div
            ref="dropzone"
            class="pdf-dropzone"
            :class="{
              'is-dragging': isDragging,
              'has-file': Boolean(selectedFile),
              'has-error': Boolean(fileError),
              'is-disabled': converting,
            }"
            role="button"
            :tabindex="converting ? -1 : 0"
            :aria-disabled="converting ? 'true' : 'false'"
            :aria-label="selectedFile ? 'Change selected PDF' : 'Upload a PDF to convert'"
            @click="openPicker"
            @keydown.enter.prevent="openPicker"
            @keydown.space.prevent="openPicker"
            @dragenter.prevent="isDragging = true"
            @dragover.prevent="isDragging = true"
            @dragleave.prevent="onDragLeave"
            @drop.prevent="onDrop"
          >
            <template v-if="selectedFile">
              <div class="pdf-selected">
                <span class="pdf-file-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                    <path d="M7 3.5h6.5L17 7v13.5H7z" stroke-linejoin="round" />
                    <path d="M13.5 3.5V7H17" stroke-linejoin="round" />
                    <path d="M9.5 11.5h5M9.5 14.5h5M9.5 17.5h3" stroke-linecap="round" />
                  </svg>
                </span>
                <div class="pdf-selected__copy">
                  <strong class="pdf-file-name">{{ selectedFile.name }}</strong>
                  <span class="pdf-file-size">{{ formatFileSize(selectedFile.size) }}</span>
                </div>
                <span class="pdf-change-hint">Click to change</span>
              </div>
            </template>
            <template v-else>
              <span class="dropzone-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
                  <path d="M7 3.5h6.5L17 7v13.5H7z" stroke-linejoin="round" />
                  <path d="M13.5 3.5V7H17" stroke-linejoin="round" />
                  <path d="M9.5 12h5M9.5 15.5h3.5" stroke-linecap="round" />
                  <path d="M18.5 15v5M16 17.5h5" stroke-linecap="round" />
                </svg>
              </span>
              <strong>Drop a PDF here, or browse</strong>
              <span>PDF only · up to 20 MB · 50 pages max</span>
            </template>
          </div>

          <p v-if="fileError" class="pdf-file-error" role="alert">{{ fileError }}</p>

          <div v-if="selectedFile" class="pdf-under-actions">
            <button
              type="button"
              class="remove-pdf-button"
              :disabled="converting"
              @click="clearAll"
            >
              Remove PDF
            </button>
          </div>

          <div class="pdf-note">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
              <circle cx="10" cy="10" r="7.2" />
              <path d="M10 9v4.2M10 6.4v.2" stroke-linecap="round" />
            </svg>
            <p>
              Works best with PDFs exported from Word, Google Docs, or websites.
              Password-protected and scanned/image-only PDFs aren’t supported yet.
            </p>
          </div>

          <button
            type="button"
            class="convert-button"
            :disabled="!canConvert"
            @click="convert"
          >
            <span v-if="converting" class="spinner" aria-hidden="true"></span>
            <svg v-else viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
              <path d="M4 5.5h8M4 10h6M4 14.5h4" stroke-linecap="round" />
              <path d="M12 12.2h4.5M14.5 10l2.5 2.2-2.5 2.2" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            {{ converting ? 'Converting…' : 'Convert to Word' }}
          </button>
        </section>

        <section class="pdf-panel result-panel" aria-labelledby="pdf-result-heading">
          <div class="pdf-panel__header">
            <span class="step-number" aria-hidden="true">2</span>
            <div>
              <h2 id="pdf-result-heading">Get your Word file</h2>
              <p>Download an editable .docx ready for Microsoft Word.</p>
            </div>
          </div>

          <div v-if="converting" class="pdf-result-loading" role="status" aria-live="polite">
            <div class="docx-skeleton" aria-hidden="true">
              <span class="docx-skeleton__icon"></span>
              <span class="docx-skeleton__line docx-skeleton__line--long"></span>
              <span class="docx-skeleton__line docx-skeleton__line--medium"></span>
              <span class="docx-skeleton__line docx-skeleton__line--short"></span>
            </div>
            <div class="loading-caption">
              <span class="spinner" aria-hidden="true"></span>
              <span>Converting your PDF…</span>
            </div>
            <p class="loading-hint">Larger PDFs with many images or tables can take a little longer.</p>
          </div>

          <div v-else-if="error" class="pdf-result-error" role="alert">
            <span class="error-icon" aria-hidden="true">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                <circle cx="10" cy="10" r="7.2" />
                <path d="M10 6.2v4.6M10 13.7v.2" stroke-linecap="round" />
              </svg>
            </span>
            <div>
              <strong>We couldn’t convert that PDF.</strong>
              <p>{{ error }}</p>
            </div>
          </div>

          <div v-else-if="result" class="pdf-result">
            <div class="pdf-ready-banner">
              <span class="ready-check" aria-hidden="true">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2">
                  <path d="m3.4 8.3 3 3 6.2-6.6" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <div>
                <strong>Your Word file is ready.</strong>
                <p>Text, images, tables, and approximate layout were carried over from the PDF.</p>
              </div>
            </div>

            <div class="docx-card">
              <span class="docx-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none">
                  <rect x="2.5" y="4.5" width="19" height="15" rx="3" fill="#2b5bd7" />
                  <path d="M6.5 8.2 8.6 15.8 10.8 10.5 13 15.8 15.1 8.2" stroke="#fff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
                  <path d="M16.5 8.5h2M16.5 12h2M16.5 15.5h2" stroke="#bcd0ff" stroke-width="1.4" stroke-linecap="round" />
                </svg>
              </span>
              <div class="docx-copy">
                <span class="docx-label">Microsoft Word document</span>
                <strong class="docx-file-name">{{ result.filename }}</strong>
                <div class="result-meta">
                  <span v-if="resultPages" class="meta-chip">{{ resultPages }}</span>
                  <span class="meta-chip">{{ resultSize }}</span>
                  <span v-if="resultTime" class="meta-chip">{{ resultTime }}</span>
                  <span class="meta-chip meta-chip--docx">.docx</span>
                </div>
              </div>
            </div>

            <div class="result-actions">
              <button
                type="button"
                class="action-button action-button--primary download-word-button"
                @click="downloadWord"
              >
                <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path d="M10 3.5v9.2M6.5 9.5l3.5 3.5 3.5-3.5M4 16.5h12" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                Download Word file
              </button>
              <button
                type="button"
                class="action-button action-button--ghost new-pdf-button"
                @click="clearAll"
              >
                New PDF
              </button>
            </div>

            <p class="result-hint">
              The file downloads as <strong>.docx</strong> and opens in Microsoft Word,
              Google Docs, LibreOffice, or WPS Office.
            </p>
          </div>

          <div v-else class="pdf-empty">
            <span class="empty-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                <path d="M6 3.5h8l4 4V20.5H6z" stroke-linejoin="round" />
                <path d="M14 3.5v4h4" stroke-linejoin="round" />
                <path d="M8.5 11.5h7M8.5 14.5h7M8.5 17.5h4.5" stroke-linecap="round" />
              </svg>
            </span>
            <strong>Your Word file will appear here.</strong>
            <p>Choose a PDF and press <span>Convert to Word</span> to get started.</p>
          </div>
        </section>
      </div>

      <p class="pdf-footnote">
        PDFs are converted on the ToolBox server, are not sent to a third-party service, and are not saved.
      </p>
    </main>
  </div>
</template>

<style scoped>
.pdf-view {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background:
    radial-gradient(circle at 90% -4%, rgba(79, 108, 255, 0.14), transparent 32%),
    radial-gradient(circle at 4% 55%, rgba(255, 107, 61, 0.08), transparent 26%),
    var(--canvas);
}

.pdf-topbar {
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

.pdf-topbar__nav {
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

.pdf-main {
  position: relative;
  z-index: 1;
  width: min(100% - 2.5rem, 72rem);
  margin: 1.4rem auto 0;
  padding-bottom: 1.5rem;
}

.pdf-intro {
  max-width: 46rem;
  margin-bottom: 1.7rem;
}

.pdf-eyebrow {
  color: #3455c9;
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.pdf-intro h1 {
  margin: 0.5rem 0 0.75rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(2.1rem, 4.3vw, 3.25rem);
  font-weight: 800;
  line-height: 1.05;
  letter-spacing: -0.05em;
  text-wrap: balance;
}

.pdf-intro p {
  max-width: 42rem;
  margin: 0;
  color: var(--muted);
  font-size: 0.98rem;
  line-height: 1.7;
}

.pdf-intro strong {
  color: var(--ink-900);
  font-weight: 700;
}

.pdf-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.94fr) minmax(0, 1.06fr);
  gap: 1.25rem;
  align-items: start;
}

.pdf-panel {
  padding: clamp(1.3rem, 2.6vw, 2rem);
  background: rgba(255, 255, 255, 0.93);
  border: 1px solid rgba(20, 25, 43, 0.06);
  border-radius: 1.6rem;
  box-shadow:
    0 18px 42px -34px rgba(20, 25, 43, 0.32),
    0 2px 6px rgba(20, 25, 43, 0.03);
}

.pdf-panel__header {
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
  background: linear-gradient(140deg, #6f8cff 0%, #4265e8 55%, #2e4bc4 100%);
  border-radius: 0.7rem;
  font-family: var(--font-display);
  font-size: 0.88rem;
  font-weight: 800;
  box-shadow: 0 8px 16px -10px rgba(46, 75, 196, 0.8);
}

.pdf-panel h2 {
  margin: 0.05rem 0 0.18rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: 1.28rem;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.pdf-panel__header p {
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
.pdf-dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  min-height: 13rem;
  padding: 1.3rem;
  color: var(--muted);
  background:
    radial-gradient(circle at 50% 20%, rgba(79, 108, 255, 0.09), transparent 45%),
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

.pdf-dropzone:hover,
.pdf-dropzone:focus-visible,
.pdf-dropzone.is-dragging {
  border-color: #4f6cff;
  background-color: #f3f5ff;
  box-shadow: 0 0 0 4px rgba(79, 108, 255, 0.1);
  outline: none;
}

.pdf-dropzone.is-dragging {
  transform: scale(1.005);
}

.pdf-dropzone.has-error {
  border-color: var(--danger-border);
  background-color: var(--danger-bg);
}

.pdf-dropzone.is-disabled {
  cursor: wait;
  opacity: 0.7;
}

.dropzone-icon {
  display: grid;
  place-items: center;
  width: 3.4rem;
  height: 3.4rem;
  margin-bottom: 0.25rem;
  color: #3455c9;
  background: #fff;
  border: 1px solid rgba(79, 108, 255, 0.18);
  border-radius: 1.1rem;
  box-shadow: 0 12px 24px -16px rgba(46, 75, 196, 0.45);
}

.dropzone-icon svg {
  width: 1.6rem;
  height: 1.6rem;
}

.pdf-dropzone strong {
  color: var(--ink-900);
  font-size: 0.95rem;
  font-weight: 700;
}

.pdf-dropzone > span:last-child {
  font-size: 0.79rem;
  color: var(--muted);
}

.pdf-dropzone.has-file {
  min-height: 0;
  padding: 1rem;
  border-style: solid;
  background: #f8f9ff;
  text-align: left;
  cursor: pointer;
}

.pdf-selected {
  display: flex;
  align-items: center;
  gap: 0.85rem;
  width: 100%;
}

.pdf-file-icon {
  display: grid;
  place-items: center;
  width: 3.2rem;
  height: 3.2rem;
  flex: none;
  color: #3455c9;
  background: #fff;
  border: 1px solid rgba(79, 108, 255, 0.18);
  border-radius: 1rem;
  box-shadow: 0 10px 20px -16px rgba(46, 75, 196, 0.4);
}

.pdf-file-icon svg {
  width: 1.55rem;
  height: 1.55rem;
}

.pdf-selected__copy {
  display: flex;
  flex-direction: column;
  gap: 0.14rem;
  min-width: 0;
  flex: 1;
}

.pdf-file-name {
  overflow: hidden;
  color: var(--ink-950);
  font-size: 0.93rem;
  font-weight: 750;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pdf-file-size {
  color: var(--muted);
  font-size: 0.76rem;
}

.pdf-change-hint {
  flex: none;
  padding: 0.38rem 0.68rem;
  color: #3455c9;
  background: #fff;
  border: 1px solid rgba(79, 108, 255, 0.2);
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
  white-space: nowrap;
}

.pdf-file-error {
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

.pdf-under-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 0.65rem;
}

.remove-pdf-button {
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

.remove-pdf-button:hover:not(:disabled) {
  color: #3455c9;
  border-color: rgba(79, 108, 255, 0.4);
}

.remove-pdf-button:disabled {
  opacity: 0.5;
}

.pdf-note {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  margin-top: 1.1rem;
  padding: 0.78rem 0.85rem;
  color: var(--ink-700);
  background: #f8f6f1;
  border: 1px solid var(--line);
  border-radius: 0.95rem;
}

.pdf-note svg {
  width: 1rem;
  height: 1rem;
  flex: none;
  margin-top: 0.12rem;
  color: #4265e8;
}

.pdf-note p {
  margin: 0;
  font-size: 0.78rem;
  line-height: 1.55;
}

.convert-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.55rem;
  width: 100%;
  margin-top: 1.1rem;
  padding: 0.9rem 1.1rem;
  color: #fff;
  background: linear-gradient(135deg, #6f8cff 0%, #4265e8 55%, #2e4bc4 100%);
  border: 0;
  border-radius: 0.95rem;
  font-size: 0.92rem;
  font-weight: 750;
  box-shadow: 0 16px 30px -18px rgba(46, 75, 196, 0.85);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    filter 0.2s ease;
}

.convert-button svg {
  width: 1.05rem;
  height: 1.05rem;
}

.convert-button:hover:not(:disabled) {
  box-shadow: 0 20px 34px -18px rgba(46, 75, 196, 0.95);
  filter: saturate(1.05);
  transform: translateY(-1px);
}

.convert-button:disabled {
  color: #fff;
  background: #d8d2c7;
  box-shadow: none;
  cursor: not-allowed;
}

.convert-button .spinner {
  border-color: rgba(255, 255, 255, 0.35);
  border-top-color: #fff;
}

/* Result panel */
.result-panel {
  min-height: 29rem;
  display: flex;
  flex-direction: column;
}

.pdf-empty,
.pdf-result-loading,
.pdf-result-error {
  flex: 1;
}

.pdf-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 2rem 1.2rem;
  text-align: center;
  background:
    radial-gradient(circle at 50% 32%, rgba(79, 108, 255, 0.08), transparent 45%),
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
  color: #3455c9;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 1.1rem;
  box-shadow: 0 14px 28px -20px rgba(20, 25, 43, 0.45);
}

.empty-icon svg {
  width: 1.65rem;
  height: 1.65rem;
}

.pdf-empty strong {
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 1.02rem;
  font-weight: 750;
  letter-spacing: -0.02em;
}

.pdf-empty p {
  max-width: 21rem;
  margin: 0;
  color: var(--muted);
  font-size: 0.82rem;
  line-height: 1.6;
}

.pdf-empty p span {
  color: var(--ink-800);
  font-weight: 700;
}

.pdf-result-loading {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 1.1rem;
  padding: 1.3rem;
  background: var(--surface-soft);
  border: 1px solid var(--line);
  border-radius: 1.2rem;
}

.docx-skeleton {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
}

.docx-skeleton__icon,
.docx-skeleton__line {
  background: linear-gradient(90deg, #e8eaf4 0%, #f6f7fc 50%, #e8eaf4 100%);
  background-size: 200% 100%;
  border-radius: 999px;
  animation: shimmer 1.4s ease-in-out infinite;
}

.docx-skeleton__icon {
  width: 3.2rem;
  height: 3.2rem;
  border-radius: 1rem;
}

.docx-skeleton__line {
  height: 0.78rem;
}

.docx-skeleton__line--long {
  width: 72%;
}

.docx-skeleton__line--medium {
  width: 52%;
}

.docx-skeleton__line--short {
  width: 36%;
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

.loading-hint {
  margin: -0.5rem 0 0;
  color: var(--muted);
  font-size: 0.76rem;
  text-align: center;
}

.pdf-result-error {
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

.pdf-result-error strong {
  display: block;
  font-size: 0.9rem;
  font-weight: 750;
}

.pdf-result-error p {
  margin: 0.25rem 0 0;
  font-size: 0.83rem;
  line-height: 1.5;
}

.pdf-result {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 1rem;
}

.pdf-ready-banner {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 0.85rem 0.9rem;
  color: var(--success);
  background: var(--success-bg);
  border: 1px solid rgba(18, 155, 103, 0.18);
  border-radius: 1rem;
}

.ready-check {
  display: grid;
  place-items: center;
  width: 1.65rem;
  height: 1.65rem;
  flex: none;
  color: #fff;
  background: var(--success);
  border-radius: 50%;
}

.ready-check svg {
  width: 0.85rem;
  height: 0.85rem;
}

.pdf-ready-banner strong {
  display: block;
  color: #0d6b4a;
  font-size: 0.9rem;
  font-weight: 750;
}

.pdf-ready-banner p {
  margin: 0.18rem 0 0;
  color: #24785c;
  font-size: 0.78rem;
  line-height: 1.5;
}

.docx-card {
  display: flex;
  align-items: flex-start;
  gap: 0.9rem;
  padding: 1rem;
  background: #fbfcff;
  border: 1px solid #e2e8fb;
  border-radius: 1.1rem;
}

.docx-icon {
  flex: none;
  width: 3.1rem;
  height: 3.1rem;
}

.docx-icon svg {
  display: block;
  width: 100%;
  height: 100%;
}

.docx-copy {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
  flex: 1;
}

.docx-label {
  color: #65739b;
  font-size: 0.69rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.docx-file-name {
  overflow-wrap: anywhere;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: 1.05rem;
  font-weight: 750;
  line-height: 1.35;
  letter-spacing: -0.02em;
}

.result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-top: 0.45rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  padding: 0.32rem 0.58rem;
  color: var(--ink-700);
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.71rem;
  font-weight: 650;
  white-space: nowrap;
}

.meta-chip--docx {
  color: #3455c9;
  background: #eff3ff;
  border-color: rgba(79, 108, 255, 0.2);
}

.result-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  margin-top: auto;
}

.action-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  flex: 1 1 auto;
  padding: 0.8rem 1rem;
  color: var(--ink-900);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 0.9rem;
  font-size: 0.84rem;
  font-weight: 700;
  transition:
    color 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease,
    transform 0.2s ease,
    box-shadow 0.2s ease;
}

.action-button svg {
  width: 1rem;
  height: 1rem;
}

.action-button:hover:not(:disabled) {
  transform: translateY(-1px);
}

.action-button--primary {
  color: #fff;
  background: linear-gradient(135deg, #6f8cff 0%, #4265e8 55%, #2e4bc4 100%);
  border-color: transparent;
  box-shadow: 0 16px 30px -20px rgba(46, 75, 196, 0.85);
}

.action-button--primary:hover:not(:disabled) {
  box-shadow: 0 20px 34px -18px rgba(46, 75, 196, 0.95);
}

.action-button--ghost {
  flex: 0 1 auto;
  color: #3455c9;
  background: #f2f5ff;
  border-color: rgba(79, 108, 255, 0.2);
}

.action-button--ghost:hover:not(:disabled) {
  border-color: rgba(79, 108, 255, 0.45);
}

.result-hint {
  margin: 0;
  color: var(--muted-light);
  font-size: 0.74rem;
  line-height: 1.5;
}

.result-hint strong {
  color: var(--muted);
}

.pdf-footnote {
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
  .pdf-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .result-panel {
    min-height: 0;
  }
}

@media (max-width: 640px) {
  .pdf-topbar,
  .pdf-main {
    width: calc(100% - 2rem);
  }

  .pdf-topbar {
    padding: 1.05rem 0;
    gap: 0.5rem;
  }

  .pdf-topbar__nav {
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

  .pdf-main {
    margin-top: 0.9rem;
  }

  .pdf-intro {
    margin-bottom: 1.2rem;
  }

  .pdf-intro h1 {
    font-size: 2.05rem;
  }

  .pdf-intro p {
    font-size: 0.9rem;
  }

  .pdf-panel {
    padding: 1.2rem 1.05rem;
    border-radius: 1.4rem;
  }

  .pdf-dropzone {
    min-height: 11.5rem;
    padding: 1rem;
  }

  .pdf-selected {
    flex-wrap: wrap;
  }

  .pdf-change-hint {
    margin-left: 4.05rem;
  }

  .result-actions {
    flex-direction: column;
  }

  .action-button,
  .action-button--ghost {
    width: 100%;
    flex: none;
  }

  .pdf-footnote {
    font-size: 0.7rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  .docx-skeleton__icon,
  .docx-skeleton__line {
    animation: none;
  }

  .back-button,
  .tool-signout-button,
  .pdf-dropzone,
  .remove-pdf-button,
  .convert-button,
  .action-button {
    transition: none;
  }
}
</style>
