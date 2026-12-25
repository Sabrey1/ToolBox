import { apiRequest } from './auth'

export const OCR_MAX_FILE_BYTES = 10 * 1024 * 1024
export const PDF_MAX_FILE_BYTES = 20 * 1024 * 1024
export const PDF_ACCEPT_STRING = '.pdf,application/pdf'
export const OCR_ACCEPTED_MIME_TYPES = [
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/webp',
  'image/bmp',
  'image/x-ms-bmp',
  'image/tiff',
  'image/x-tiff',
  'image/x-png',
]
export const OCR_ACCEPT_STRING = [
  '.png',
  '.jpg',
  '.jpeg',
  '.webp',
  '.bmp',
  '.tif',
  '.tiff',
  'image/png',
  'image/jpeg',
  'image/webp',
  'image/bmp',
  'image/tiff',
].join(',')

const IMAGE_EXTENSION = /\.(png|jpe?g|webp|bmp|tiff?)$/i
const UNSUPPORTED_MESSAGE =
  'Unsupported image. Use PNG, JPG, WebP, BMP, or TIFF.'
const PDF_EXTENSION = /\.pdf$/i
const UNSUPPORTED_PDF_MESSAGE =
  'Unsupported file. Choose a PDF document.'

export function validateOcrFile(file) {
  if (!file) {
    return 'Choose an image to convert.'
  }
  if (file.size === 0) {
    return 'This file is empty. Choose another image.'
  }
  if (file.size > OCR_MAX_FILE_BYTES) {
    return 'Image must be 10 MB or smaller.'
  }

  const mimeType = (file.type || '').toLowerCase()
  if (mimeType && mimeType !== 'application/octet-stream') {
    return OCR_ACCEPTED_MIME_TYPES.includes(mimeType) ? '' : UNSUPPORTED_MESSAGE
  }
  return IMAGE_EXTENSION.test(file.name || '') ? '' : UNSUPPORTED_MESSAGE
}

export function fetchOcrLanguages(token) {
  return apiRequest('/api/tools/image-to-text/languages', { token })
}

export function extractImageToText({ token, file, language = 'auto' } = {}) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('language', language || 'auto')
  return apiRequest('/api/tools/image-to-text', {
    method: 'POST',
    body: formData,
    token,
  })
}

export function validatePdfFile(file) {
  if (!file) {
    return 'Choose a PDF to convert.'
  }
  if (file.size === 0) {
    return 'This file is empty. Choose another PDF.'
  }
  if (file.size > PDF_MAX_FILE_BYTES) {
    return 'PDF must be 20 MB or smaller.'
  }

  const mimeType = (file.type || '').toLowerCase()
  if (mimeType && mimeType !== 'application/octet-stream') {
    return mimeType === 'application/pdf' ? '' : UNSUPPORTED_PDF_MESSAGE
  }
  return PDF_EXTENSION.test(file.name || '') ? '' : UNSUPPORTED_PDF_MESSAGE
}

function filenameFromContentDisposition(header) {
  if (typeof header !== 'string' || !header) {
    return 'converted.docx'
  }
  const utf8Match = header.match(/filename\*\s*=\s*UTF-8''([^;]+)/i)
  if (utf8Match) {
    try {
      return decodeURIComponent(utf8Match[1].trim())
    } catch {
      // Fall through to the plain filename parameter.
    }
  }
  const plainMatch = header.match(/filename\s*=\s*"([^"]+)"|filename\s*=\s*([^;\s]+)/i)
  const name = plainMatch ? (plainMatch[1] || plainMatch[2] || '').trim() : ''
  return name || 'converted.docx'
}

function parseNonNegativeInt(value) {
  if (value === null || value === undefined || value === '') {
    return null
  }
  const number = Number.parseInt(value, 10)
  return Number.isFinite(number) && number >= 0 ? number : null
}

export async function convertPdfToWord({ token, file } = {}) {
  const formData = new FormData()
  formData.append('file', file)
  const { blob, headers } = await apiRequest('/api/tools/pdf-to-word', {
    method: 'POST',
    body: formData,
    token,
    responseType: 'blob',
  })
  return {
    blob,
    filename: filenameFromContentDisposition(headers?.get?.('content-disposition')),
    pages: parseNonNegativeInt(headers?.get?.('x-pdf-pages')),
    processingMs: parseNonNegativeInt(headers?.get?.('x-conversion-time-ms')),
  }
}
