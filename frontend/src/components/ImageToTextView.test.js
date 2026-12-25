import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/auth'
import { extractImageToText, fetchOcrLanguages } from '../api/tools'
import ImageToTextView from './ImageToTextView.vue'

vi.mock('../api/tools', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    fetchOcrLanguages: vi.fn(),
    extractImageToText: vi.fn(),
  }
})

const AUTO_LABEL = 'Auto-detect (all 17 languages)'
const OCR_RESULT = {
  text: 'Hello world\nSecond line',
  language: 'auto',
  language_label: AUTO_LABEL,
  auto_detected: true,
  processing_ms: 412,
  image: { width: 1200, height: 800 },
}

const originalCreateObjectURL = URL.createObjectURL
const originalRevokeObjectURL = URL.revokeObjectURL
const mountedWrappers = []

function makeFile({
  name = 'receipt.png',
  type = 'image/png',
  content = 'fake image bytes',
} = {}) {
  return new File([content], name, { type })
}

async function mountView(props = { token: 'jwt-token' }) {
  const wrapper = mount(ImageToTextView, { props })
  mountedWrappers.push(wrapper)
  await flushPromises()
  return wrapper
}

async function selectFile(wrapper, file = makeFile()) {
  const input = wrapper.find('input[type="file"]')
  Object.defineProperty(input.element, 'files', {
    value: [file],
    configurable: true,
  })
  await input.trigger('change')
  await flushPromises()
}

async function selectFileAndExtract(wrapper, file = makeFile(), result = OCR_RESULT) {
  extractImageToText.mockResolvedValue(result)
  await selectFile(wrapper, file)
  await wrapper.find('.extract-button').trigger('click')
  await flushPromises()
}

beforeEach(() => {
  fetchOcrLanguages.mockReset()
  fetchOcrLanguages.mockResolvedValue({
    auto: AUTO_LABEL,
    languages: [
      { code: 'eng', label: 'English' },
      { code: 'khm', label: 'Khmer' },
    ],
  })
  extractImageToText.mockReset()
  URL.createObjectURL = vi.fn(() => 'blob:mock-preview')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  while (mountedWrappers.length) {
    mountedWrappers.pop().unmount()
  }
  URL.createObjectURL = originalCreateObjectURL
  URL.revokeObjectURL = originalRevokeObjectURL
  delete window.navigator.clipboard
  document.body.innerHTML = ''
})

describe('ImageToTextView', () => {
  it('loads languages and starts with an empty upload/result state', async () => {
    const wrapper = await mountView()

    expect(fetchOcrLanguages).toHaveBeenCalledWith('jwt-token')
    const select = wrapper.find('#ocr-language')
    expect(select.findAll('option').map((option) => option.text())).toEqual([
      AUTO_LABEL,
      'English',
      'Khmer',
    ])
    expect(select.element.value).toBe('auto')
    expect(wrapper.find('input[type="file"]').attributes('accept')).toContain('.png')
    expect(wrapper.text()).toContain('Drop an image here, or browse')
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Your extracted text will appear here.')
    expect(wrapper.find('.ocr-result-text').exists()).toBe(false)
    expect(wrapper.find('.khmer-note').text()).toContain('dedicated Chakkhu OCR model')
    expect(wrapper.find('.khmer-note').text()).toContain('Khmer + English')
  })

  it('loads languages and extracts text with no login token', async () => {
    extractImageToText.mockResolvedValue(OCR_RESULT)
    const wrapper = await mountView({})
    const file = makeFile()

    expect(fetchOcrLanguages).toHaveBeenCalledWith('')
    await selectFile(wrapper, file)
    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    expect(extractImageToText).toHaveBeenCalledWith({
      token: '',
      file,
      language: 'auto',
    })
    expect(wrapper.find('.ocr-result-text').element.value).toBe(OCR_RESULT.text)
  })

  it('shows a preview and extracts text with the default auto language', async () => {
    extractImageToText.mockResolvedValue(OCR_RESULT)
    const wrapper = await mountView()
    const file = makeFile()

    await selectFile(wrapper, file)

    expect(URL.createObjectURL).toHaveBeenCalledWith(file)
    const preview = wrapper.find('.ocr-preview')
    expect(preview.exists()).toBe(true)
    expect(preview.attributes('src')).toBe('blob:mock-preview')
    expect(preview.attributes('alt')).toBe('Selected image preview')
    expect(wrapper.text()).toContain('receipt.png')
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeUndefined()

    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    expect(extractImageToText).toHaveBeenCalledWith({
      token: 'jwt-token',
      file,
      language: 'auto',
    })
    expect(wrapper.find('.ocr-result-text').element.value).toBe(OCR_RESULT.text)
    const resultText = wrapper.find('.ocr-result').text()
    expect(resultText).toContain(AUTO_LABEL)
    expect(resultText).toContain('23 characters')
    expect(resultText).toContain('4 words')
    expect(resultText).toContain('412 ms')
    expect(resultText).toContain('1200 × 800 px')
    expect(wrapper.find('.ocr-empty').exists()).toBe(false)
  })

  it('accepts a dropped image and lets the user pick a manual language', async () => {
    const wrapper = await mountView()
    const file = makeFile({ name: 'khmer-doc.webp', type: 'image/webp' })
    extractImageToText.mockResolvedValue({
      ...OCR_RESULT,
      text: 'សួស្តី',
      language: 'khm',
      language_label: 'Khmer',
      auto_detected: false,
    })

    await wrapper.find('.ocr-dropzone').trigger('drop', {
      dataTransfer: { files: [file] },
    })
    await flushPromises()
    expect(wrapper.find('.ocr-preview').exists()).toBe(true)
    expect(wrapper.text()).toContain('khmer-doc.webp')

    await wrapper.find('#ocr-language').setValue('khm')
    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    expect(extractImageToText).toHaveBeenCalledWith({
      token: 'jwt-token',
      file,
      language: 'khm',
    })
    expect(wrapper.find('.ocr-result').text()).toContain('Khmer')
    expect(wrapper.find('.ocr-result-text').element.value).toBe('សួស្តី')
  })

  it('shows a loading state while OCR is running and disables actions', async () => {
    let resolveExtract
    extractImageToText.mockReturnValue(
      new Promise((resolve) => {
        resolveExtract = resolve
      }),
    )
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    const button = wrapper.find('.extract-button')
    expect(button.attributes('disabled')).toBeDefined()
    expect(button.text()).toContain('Reading image…')
    expect(wrapper.find('.ocr-result-loading').exists()).toBe(true)
    expect(wrapper.find('.ocr-result-loading').attributes('role')).toBe('status')
    expect(wrapper.find('.remove-file-button').attributes('disabled')).toBeDefined()

    resolveExtract(OCR_RESULT)
    await flushPromises()

    expect(wrapper.find('.ocr-result-loading').exists()).toBe(false)
    expect(wrapper.find('.extract-button').text()).toContain('Extract text')
    expect(wrapper.find('.ocr-result-text').exists()).toBe(true)
  })

  it('copies and downloads the extracted text', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(window.navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    })
    const clickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {})
    const wrapper = await mountView()
    await selectFileAndExtract(wrapper)

    await wrapper.find('.copy-button').trigger('click')
    await flushPromises()

    expect(writeText).toHaveBeenCalledWith(OCR_RESULT.text)
    expect(wrapper.find('.copy-button').text()).toBe('Copied!')

    await wrapper.find('.download-button').trigger('click')

    const blob = URL.createObjectURL.mock.calls.at(-1)[0]
    expect(blob).toBeInstanceOf(Blob)
    expect(blob.type).toContain('text/plain')
    expect(clickSpy).toHaveBeenCalledTimes(1)
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock-preview')
  })

  it('clears the image and result with New image', async () => {
    const wrapper = await mountView()
    await selectFileAndExtract(wrapper)

    await wrapper.find('.new-image-button').trigger('click')
    await flushPromises()

    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock-preview')
    expect(wrapper.find('.ocr-preview').exists()).toBe(false)
    expect(wrapper.find('.ocr-result-text').exists()).toBe(false)
    expect(wrapper.text()).toContain('Drop an image here, or browse')
    expect(wrapper.text()).toContain('Your extracted text will appear here.')
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeDefined()
  })

  it('rejects unsupported files before calling the API', async () => {
    const wrapper = await mountView()
    const badFile = makeFile({ name: 'document.pdf', type: 'application/pdf' })

    await selectFile(wrapper, badFile)

    expect(wrapper.find('[role="alert"]').text()).toMatch(/unsupported image/i)
    expect(wrapper.find('.ocr-preview').exists()).toBe(false)
    expect(URL.createObjectURL).not.toHaveBeenCalled()
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeDefined()
    expect(extractImageToText).not.toHaveBeenCalled()
  })

  it('shows an OCR engine error and allows retrying', async () => {
    extractImageToText.mockRejectedValue(
      new ApiError('OCR engine is unavailable right now', 503),
    )
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.ocr-result-error').text()).toContain(
      'OCR engine is unavailable right now',
    )
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeUndefined()
    expect(wrapper.find('.ocr-result-loading').exists()).toBe(false)
  })

  it('shows a useful empty state when the image contains no readable text', async () => {
    const wrapper = await mountView()
    await selectFileAndExtract(wrapper, makeFile(), { ...OCR_RESULT, text: '' })

    expect(wrapper.find('.ocr-no-text').text()).toMatch(/no readable text/i)
    expect(wrapper.find('.ocr-result-text').exists()).toBe(false)
    expect(wrapper.find('.copy-button').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.download-button').attributes('disabled')).toBeDefined()
  })

  it('shows the API error when OCR returns 401', async () => {
    extractImageToText.mockRejectedValue(
      new ApiError('Invalid or expired access token', 401),
    )
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.extract-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.ocr-result-error').text()).toContain(
      'Invalid or expired access token',
    )
    expect(wrapper.find('.extract-button').attributes('disabled')).toBeUndefined()
  })

  it('keeps auto-detect available when loading languages returns 401', async () => {
    fetchOcrLanguages.mockRejectedValue(
      new ApiError('Invalid or expired access token', 401),
    )

    const wrapper = await mountView()

    expect(wrapper.find('#ocr-language').findAll('option')).toHaveLength(1)
    expect(wrapper.find('#ocr-language').text()).toContain('Auto-detect')
  })

  it('keeps auto-detect available when loading the language list fails', async () => {
    fetchOcrLanguages.mockRejectedValue(new ApiError('Unable to reach the server.', 0))

    const wrapper = await mountView()

    expect(wrapper.find('#ocr-language').findAll('option')).toHaveLength(1)
    expect(wrapper.find('#ocr-language').text()).toContain('Auto-detect')
    expect(wrapper.find('.extract-button').exists()).toBe(true)
  })

  it('revokes the preview URL on unmount', async () => {
    const wrapper = await mountView()
    await selectFile(wrapper)

    wrapper.unmount()
    mountedWrappers.pop()

    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock-preview')
  })

  it('renders without the old dashboard navigation and sign-out controls', async () => {
    const wrapper = await mountView()

    expect(wrapper.find('.ocr-topbar').exists()).toBe(false)
    expect(wrapper.find('.back-button').exists()).toBe(false)
    expect(wrapper.find('.tool-signout-button').exists()).toBe(false)
  })
})
