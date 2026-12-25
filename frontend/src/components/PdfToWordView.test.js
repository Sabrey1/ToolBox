import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/auth'
import { convertPdfToWord } from '../api/tools'
import PdfToWordView from './PdfToWordView.vue'

vi.mock('../api/tools', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    convertPdfToWord: vi.fn(),
  }
})

const DOCX_BLOB = new Blob(['docx-bytes'], {
  type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
})
const RESULT = {
  blob: DOCX_BLOB,
  filename: 'report.docx',
  pages: 2,
  processingMs: 345,
}

const originalCreateObjectURL = URL.createObjectURL
const originalRevokeObjectURL = URL.revokeObjectURL
const mountedWrappers = []

function makePdfFile(name = 'report.pdf', content = '%PDF-1.4 fake pdf bytes') {
  return new File([content], name, { type: 'application/pdf' })
}

async function mountView(props = { token: 'jwt-token' }) {
  const wrapper = mount(PdfToWordView, { props })
  mountedWrappers.push(wrapper)
  await flushPromises()
  return wrapper
}

async function selectFile(wrapper, file = makePdfFile()) {
  const input = wrapper.find('input[type="file"]')
  Object.defineProperty(input.element, 'files', {
    value: [file],
    configurable: true,
  })
  await input.trigger('change')
  await flushPromises()
}

async function selectAndConvert(wrapper, file = makePdfFile(), result = RESULT) {
  convertPdfToWord.mockResolvedValue(result)
  await selectFile(wrapper, file)
  await wrapper.find('.convert-button').trigger('click')
  await flushPromises()
}

beforeEach(() => {
  convertPdfToWord.mockReset()
  URL.createObjectURL = vi.fn(() => 'blob:download')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  while (mountedWrappers.length) {
    mountedWrappers.pop().unmount()
  }
  URL.createObjectURL = originalCreateObjectURL
  URL.revokeObjectURL = originalRevokeObjectURL
  document.body.innerHTML = ''
})

describe('PdfToWordView', () => {
  it('starts with an empty PDF and result state', async () => {
    const wrapper = await mountView()

    expect(wrapper.find('#pdf-heading').text()).toBe('Convert PDFs into editable Word files.')
    expect(wrapper.find('input[type="file"]').attributes('accept')).toContain('.pdf')
    expect(wrapper.text()).toContain('Drop a PDF here, or browse')
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Your Word file will appear here.')
    expect(wrapper.find('.pdf-result').exists()).toBe(false)
  })

  it('converts a PDF with no login token', async () => {
    convertPdfToWord.mockResolvedValue(RESULT)
    const wrapper = await mountView({})
    const file = makePdfFile()

    await selectFile(wrapper, file)
    await wrapper.find('.convert-button').trigger('click')
    await flushPromises()

    expect(convertPdfToWord).toHaveBeenCalledWith({ token: '', file })
    expect(wrapper.find('.pdf-result').exists()).toBe(true)
  })

  it('selects a PDF and converts it into a downloadable Word file', async () => {
    convertPdfToWord.mockResolvedValue(RESULT)
    const wrapper = await mountView()
    const file = makePdfFile()

    await selectFile(wrapper, file)

    expect(wrapper.find('.pdf-file-name').text()).toBe('report.pdf')
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeUndefined()

    await wrapper.find('.convert-button').trigger('click')
    await flushPromises()

    expect(convertPdfToWord).toHaveBeenCalledWith({ token: 'jwt-token', file })
    const resultText = wrapper.find('.pdf-result').text()
    expect(resultText).toContain('Your Word file is ready.')
    expect(resultText).toContain('report.docx')
    expect(resultText).toContain('2 pages')
    expect(resultText).toContain('345 ms')
    expect(wrapper.find('.download-word-button').exists()).toBe(true)
    expect(wrapper.find('.new-pdf-button').exists()).toBe(true)
    expect(wrapper.find('.pdf-empty').exists()).toBe(false)
  })

  it('accepts a dropped PDF and shows a loading state while converting', async () => {
    let resolveConversion
    convertPdfToWord.mockReturnValue(
      new Promise((resolve) => {
        resolveConversion = resolve
      }),
    )
    const wrapper = await mountView()
    const file = makePdfFile('dropped.pdf')

    await wrapper.find('.pdf-dropzone').trigger('drop', {
      dataTransfer: { files: [file] },
    })
    await flushPromises()
    expect(wrapper.find('.pdf-file-name').text()).toBe('dropped.pdf')

    await wrapper.find('.convert-button').trigger('click')
    await flushPromises()

    const button = wrapper.find('.convert-button')
    expect(button.attributes('disabled')).toBeDefined()
    expect(button.text()).toContain('Converting…')
    expect(wrapper.find('.pdf-result-loading').attributes('role')).toBe('status')
    expect(wrapper.find('.remove-pdf-button').attributes('disabled')).toBeDefined()

    resolveConversion(RESULT)
    await flushPromises()

    expect(wrapper.find('.pdf-result-loading').exists()).toBe(false)
    expect(wrapper.find('.convert-button').text()).toContain('Convert to Word')
    expect(wrapper.find('.pdf-result').exists()).toBe(true)
  })

  it('downloads the converted Word file and revokes its URL asynchronously', async () => {
    let clicked = null
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function recordClick() {
      clicked = { href: this.href, download: this.download }
    })
    const wrapper = await mountView()
    await selectAndConvert(wrapper)

    await wrapper.find('.download-word-button').trigger('click')
    await new Promise((resolve) => setTimeout(resolve, 0))

    expect(URL.createObjectURL).toHaveBeenCalledWith(DOCX_BLOB)
    expect(clicked).toEqual({ href: 'blob:download', download: 'report.docx' })
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:download')
  })

  it('rejects non-PDF files before calling the API', async () => {
    const wrapper = await mountView()
    const badFile = new File(['not a pdf'], 'resume.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })

    await selectFile(wrapper, badFile)

    expect(wrapper.find('[role="alert"]').text()).toMatch(/unsupported file/i)
    expect(wrapper.find('.pdf-file-name').exists()).toBe(false)
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeDefined()
    expect(convertPdfToWord).not.toHaveBeenCalled()
  })

  it('rejects PDFs larger than 20 MB on the client', async () => {
    const wrapper = await mountView()
    const hugeFile = {
      name: 'huge.pdf',
      type: 'application/pdf',
      size: 20 * 1024 * 1024 + 1,
    }

    await selectFile(wrapper, hugeFile)

    expect(wrapper.find('[role="alert"]').text()).toBe('PDF must be 20 MB or smaller.')
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeDefined()
    expect(convertPdfToWord).not.toHaveBeenCalled()
  })

  it('shows a conversion error and allows retrying', async () => {
    convertPdfToWord.mockRejectedValue(
      new ApiError('Password-protected PDFs are not supported', 400),
    )
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.convert-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.pdf-result-error').text()).toContain(
      'Password-protected PDFs are not supported',
    )
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeUndefined()
    expect(wrapper.find('.pdf-result-loading').exists()).toBe(false)
  })

  it('shows the API error when conversion returns 401', async () => {
    convertPdfToWord.mockRejectedValue(
      new ApiError('Invalid or expired access token', 401),
    )
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.convert-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.pdf-result-error').text()).toContain(
      'Invalid or expired access token',
    )
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeUndefined()
  })

  it('clears the PDF and result with New PDF', async () => {
    const wrapper = await mountView()
    await selectAndConvert(wrapper)

    await wrapper.find('.new-pdf-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.pdf-file-name').exists()).toBe(false)
    expect(wrapper.find('.pdf-result').exists()).toBe(false)
    expect(wrapper.text()).toContain('Drop a PDF here, or browse')
    expect(wrapper.text()).toContain('Your Word file will appear here.')
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeDefined()
  })

  it('removes a selected PDF before conversion', async () => {
    const wrapper = await mountView()
    await selectFile(wrapper)

    await wrapper.find('.remove-pdf-button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.pdf-file-name').exists()).toBe(false)
    expect(wrapper.find('.convert-button').attributes('disabled')).toBeDefined()
    expect(convertPdfToWord).not.toHaveBeenCalled()
  })

  it('renders without the old dashboard navigation and sign-out controls', async () => {
    const wrapper = await mountView()

    expect(wrapper.find('.pdf-topbar').exists()).toBe(false)
    expect(wrapper.find('.back-button').exists()).toBe(false)
    expect(wrapper.find('.tool-signout-button').exists()).toBe(false)
  })
})
