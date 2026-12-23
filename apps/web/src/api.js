const base = (import.meta.env.VITE_API_BASE_URL || 'https://mzansi-vvfu.onrender.com/api/v1').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(status, data, retryAfter) {
    const detail = data?.error?.details
    const fields = detail && typeof detail === 'object'
      ? Object.values(detail).flat().filter(value => typeof value === 'string')
      : []
    super(fields.join(' ') || data?.detail || data?.error?.message || 'Something went wrong. Please try again.')
    this.status = status
    this.retryAfter = Number(retryAfter) || 0
  }
}

let pending = 0
export const pendingRequests = () => pending

export async function request(...args) {
  pending++
  if (pending === 1) window.dispatchEvent(new Event('mzansi-request'))
  try { return await send(...args) }
  finally {
    pending--
    if (!pending) window.dispatchEvent(new Event('mzansi-request'))
  }
}

async function send(path, { method = 'GET', body, token, signal, keepalive, download = false } = {}) {
  const form = body instanceof FormData
  let response
  try {
    response = await fetch(base + path, {
      method,
      signal,
      keepalive,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined && !form && { 'Content-Type': 'application/json' }),
        ...(token && { Authorization: 'Bearer ' + token }),
      },
      body: form || body === undefined ? body : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('We could not reach Mzansi. Check your connection and try again.')
  }
  if (response.ok && download) return response.blob()
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, data, response.headers.get('Retry-After'))
  return data
}

export function nextPage(url) {
  const { pathname, search } = new URL(url, window.location.origin)
  const prefix = new URL(base, window.location.origin).pathname
  if (!pathname.startsWith(prefix + '/')) throw new Error('Invalid page link.')
  return pathname.slice(prefix.length) + search
}
