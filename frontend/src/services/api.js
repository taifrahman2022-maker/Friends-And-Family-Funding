// Thin wrapper around fetch. The login token lives in sessionStorage so it is cleared
// when the browser is closed.

const BASE = import.meta.env.VITE_API_URL || ''

// Full address of an API path, for <img src> and links that open outside fetch().
export const apiUrl = (path) => `${BASE}${path}`
const TOKEN_KEY = 'faff_token'

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  constructor(message, status, details) {
    super(message)
    this.status = status
    this.details = details
  }
}

async function request(method, path, body) {
  const headers = { Accept: 'application/json' }
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  const isForm = body instanceof FormData // file uploads: the browser sets the multipart header
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const payload = body === undefined ? undefined : isForm ? body : JSON.stringify(body)
  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload })
  if (res.status === 401 && token) {
    tokenStore.clear()
    window.dispatchEvent(new Event('faff:logout'))
  }
  const data = res.headers.get('content-type')?.includes('application/json') ? await res.json() : null
  if (!res.ok) throw new ApiError(data?.error || `Request failed (${res.status})`, res.status, data?.details)
  return data
}

// The free server sleeps after 15 quiet minutes and takes about a minute to start.
// Calling this as soon as the site opens starts it while the person is still typing.
let wakePromise = null
export function wakeServer() {
  if (!wakePromise) {
    wakePromise = fetch(`${BASE}/api/health`, { cache: 'no-store' }).catch(() => null)
  }
  return wakePromise
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b = {}) => request('POST', p, b),
  patch: (p, b = {}) => request('PATCH', p, b),
  put: (p, b = {}) => request('PUT', p, b),
  delete: (p) => request('DELETE', p),
  upload: (p, formData) => request('POST', p, formData),
}

async function fetchBlob(path) {
  const res = await fetch(`${BASE}${path}`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
  if (!res.ok) throw new ApiError('Could not load the file', res.status)
  return res.blob()
}
api.blob = fetchBlob

export async function download(path, filename) {
  const res = await fetch(`${BASE}${path}`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
  if (!res.ok) throw new ApiError('Download failed', res.status)
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
