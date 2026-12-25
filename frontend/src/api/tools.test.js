import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './auth'
import {
  OCR_ACCEPT_STRING,
  convertPdfToWord,
  extractImageToText,
  fetchOcrLanguages,
  validateOcrFile,
  validatePdfFile,
} from './tools'

function jsonResponse(body, { ok = true, status = 200 } = {}) {
  return { ok, status, json: vi.fn().mockResolvedValue(body) }
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

describe('validateOcrFile', () => {
  it('rejects a missing file', () => {
    expect(validateOcrFile(null)).toMatch(/choose an image/i)
  })

  it('rejects an empty file', () => {
    expect(validateOcrFile(new File([], 'empty.png', { type: 'image/png' }))).toMatch(/empty/i)
  })

  it('rejects files larger than 10 MB', () => {
    const file = { name: 'huge.png', type: 'image/png', size: 10 * 1024 * 1024 + 1 }

    expect(validateOcrFile(file)).toBe('Image must be 10 MB or smaller.')
  })

  it('accepts supported MIME types', () => {
    for (const type of ['image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/tiff']) {
      const file = { name: 'photo.bin', type, size: 1024 }
      expect(validateOcrFile(file)).toBe('')
    }
  })

  it('rejects unsupported MIME types even with an image-looking name', () => {
    const file = { name: 'document.png', type: 'application/pdf', size: 1024 }

    expect(validateOcrFile(file)).toMatch(/unsupported image/i)
  })

  it('falls back to the extension when the browser gives no MIME type', () => {
    expect(validateOcrFile({ name: 'Receipt.JPG', type: '', size: 1024 })).toBe('')
    expect(validateOcrFile({ name: 'notes.txt', type: '', size: 1024 })).toMatch(/unsupported image/i)
  })
})

describe('OCR API client', () => {
  it('exposes an accept string with all supported extensions', () => {
    for (const ext of ['.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff']) {
      expect(OCR_ACCEPT_STRING).toContain(ext)
    }
  })

  it('fetches supported languages with the bearer token', async () => {
    const payload = { auto: 'Auto-detect (all 17 languages)', languages: [{ code: 'eng', label: 'English' }] }
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(payload))
    vi.stubGlobal('fetch', fetchMock)

    const result = await fetchOcrLanguages('jwt-token')

    expect(fetchMock).toHaveBeenCalledWith('/api/tools/image-to-text/languages', {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer jwt-token',
      },
    })
    expect(result).toEqual(payload)
  })

  it('uploads the image and auto language as multipart form data', async () => {
    const payload = { text: 'Hello', language: 'auto', auto_detected: true }
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(payload))
    vi.stubGlobal('fetch', fetchMock)
    const file = new File(['image-bytes'], 'photo.png', { type: 'image/png' })

    const result = await extractImageToText({ token: 'jwt-token', file })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/tools/image-to-text')
    expect(options.method).toBe('POST')
    expect(options.headers).toEqual({
      Accept: 'application/json',
      Authorization: 'Bearer jwt-token',
    })
    expect(options.headers['Content-Type']).toBeUndefined()
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('file').name).toBe('photo.png')
    expect(options.body.get('language')).toBe('auto')
    expect(result).toEqual(payload)
  })

  it('sends the manually selected language', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ text: 'សួស្តី' }))
    vi.stubGlobal('fetch', fetchMock)
    const file = new File(['image-bytes'], 'khmer.png', { type: 'image/png' })

    await extractImageToText({ token: 'jwt-token', file, language: 'khm' })

    expect(fetchMock.mock.calls[0][1].body.get('language')).toBe('khm')
  })

  it('uses VITE_API_BASE_URL for OCR requests when configured', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://toolbox-f4fa.onrender.com/')
    vi.resetModules()
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ text: 'Hello' }))
    vi.stubGlobal('fetch', fetchMock)
    const { extractImageToText: extractWithBase } = await import('./tools')
    const file = new File(['image-bytes'], 'photo.png', { type: 'image/png' })

    await extractWithBase({ file })

    expect(fetchMock.mock.calls[0][0]).toBe(
      'https://toolbox-f4fa.onrender.com/api/tools/image-to-text',
    )
  })

  it('maps backend OCR failures to ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'OCR engine is unavailable right now' }, { ok: false, status: 503 }),
      ),
    )
    const file = new File(['image-bytes'], 'photo.png', { type: 'image/png' })

    const error = await extractImageToText({ token: 'jwt-token', file }).catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(503)
    expect(error.message).toBe('OCR engine is unavailable right now')
  })

  it('surfaces a 401 so the UI can return to sign-in', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'Invalid or expired access token' }, { ok: false, status: 401 }),
      ),
    )
    const file = new File(['image-bytes'], 'photo.png', { type: 'image/png' })

    const error = await extractImageToText({ token: 'expired-token', file }).catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(401)
  })
})

function blobResponse(blob, headers = {}) {
  const headerMap = Object.fromEntries(
    Object.entries(headers).map(([key, value]) => [key.toLowerCase(), value]),
  )
  return {
    ok: true,
    status: 200,
    blob: vi.fn().mockResolvedValue(blob),
    headers: { get: (name) => headerMap[String(name).toLowerCase()] ?? null },
  }
}

describe('validatePdfFile', () => {
  it('rejects a missing file', () => {
    expect(validatePdfFile(null)).toMatch(/choose a pdf/i)
  })

  it('rejects an empty file', () => {
    expect(validatePdfFile(new File([], 'empty.pdf', { type: 'application/pdf' }))).toMatch(/empty/i)
  })

  it('rejects files larger than 20 MB', () => {
    const file = { name: 'huge.pdf', type: 'application/pdf', size: 20 * 1024 * 1024 + 1 }

    expect(validatePdfFile(file)).toBe('PDF must be 20 MB or smaller.')
  })

  it('accepts PDF MIME types and falls back to the .pdf extension', () => {
    expect(validatePdfFile({ name: 'report.bin', type: 'application/pdf', size: 2048 })).toBe('')
    expect(validatePdfFile({ name: 'Report.PDF', type: '', size: 2048 })).toBe('')
  })

  it('rejects non-PDF files', () => {
    expect(validatePdfFile({ name: 'notes.docx', type: 'application/msword', size: 2048 })).toMatch(
      /unsupported file/i,
    )
    expect(validatePdfFile({ name: 'notes.txt', type: '', size: 2048 })).toMatch(/unsupported file/i)
  })
})

describe('convertPdfToWord', () => {
  it('uploads the PDF and parses the returned blob and metadata headers', async () => {
    const docxBlob = new Blob(['docx-bytes'], {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    })
    const encodedFilename = encodeURIComponent('សេចក្តីរាយការណ៍.docx')
    const fetchMock = vi.fn().mockResolvedValue(
      blobResponse(docxBlob, {
        'content-disposition': `attachment; filename="converted.docx"; filename*=UTF-8''${encodedFilename}`,
        'x-pdf-pages': '3',
        'x-conversion-time-ms': '1234',
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    const file = new File(['%PDF-1.4'], 'report.pdf', { type: 'application/pdf' })

    const result = await convertPdfToWord({ token: 'jwt-token', file })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/tools/pdf-to-word')
    expect(options.method).toBe('POST')
    expect(options.headers).toEqual({
      Accept: 'application/json',
      Authorization: 'Bearer jwt-token',
    })
    expect(options.headers['Content-Type']).toBeUndefined()
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('file').name).toBe('report.pdf')
    expect(result).toEqual({
      blob: docxBlob,
      filename: 'សេចក្តីរាយការណ៍.docx',
      pages: 3,
      processingMs: 1234,
    })
  })

  it('falls back to the plain or default filename and missing metadata', async () => {
    const docxBlob = new Blob(['docx-bytes'])
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(blobResponse(docxBlob, {})))
    const file = new File(['%PDF-1.4'], 'report.pdf', { type: 'application/pdf' })

    const result = await convertPdfToWord({ token: 'jwt-token', file })

    expect(result.filename).toBe('converted.docx')
    expect(result.pages).toBeNull()
    expect(result.processingMs).toBeNull()
  })

  it('parses a plain quoted Content-Disposition filename', async () => {
    const docxBlob = new Blob(['docx-bytes'])
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        blobResponse(docxBlob, { 'content-disposition': 'attachment; filename="My Report.docx"' }),
      ),
    )
    const file = new File(['%PDF-1.4'], 'My Report.pdf', { type: 'application/pdf' })

    const result = await convertPdfToWord({ token: 'jwt-token', file })

    expect(result.filename).toBe('My Report.docx')
  })

  it('maps backend conversion failures to ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          { detail: 'Password-protected PDFs are not supported' },
          { ok: false, status: 400 },
        ),
      ),
    )
    const file = new File(['%PDF-1.4'], 'locked.pdf', { type: 'application/pdf' })

    const error = await convertPdfToWord({ token: 'jwt-token', file }).catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(400)
    expect(error.message).toBe('Password-protected PDFs are not supported')
  })

  it('maps busy and timeout statuses from the API', async () => {
    for (const [status, detail] of [
      [429, 'PDF converter is busy right now. Please try again in a moment.'],
      [504, 'PDF conversion timed out. Try a smaller or simpler PDF.'],
    ]) {
      vi.stubGlobal(
        'fetch',
        vi.fn().mockResolvedValue(jsonResponse({ detail }, { ok: false, status })),
      )
      const file = new File(['%PDF-1.4'], 'report.pdf', { type: 'application/pdf' })

      const error = await convertPdfToWord({ token: 'jwt-token', file }).catch((caught) => caught)

      expect(error).toBeInstanceOf(ApiError)
      expect(error.status).toBe(status)
      expect(error.message).toBe(detail)
    }
  })
})
