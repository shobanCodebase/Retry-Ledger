// Single source of truth for backend communication. Every function
// here returns exactly what the API returns -- no transformation,
// no computed business fields, no fabrication. Rank/sort-by-EV for
// display purposes is the only allowed derived value (pure display
// ordering, not a decision).

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : JSON.stringify(detail))
    this.status = status
    this.detail = detail
  }
}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch (e) {
    // network-level failure (backend unreachable) -- distinct from
    // an HTTP error response, so the UI can show "backend unavailable"
    throw new ApiError(0, 'Backend unreachable. Is the API running?')
  }

  let body = null
  try {
    body = await res.json()
  } catch {
    // no JSON body -- fine for some error responses
  }

  if (!res.ok) {
    throw new ApiError(res.status, body?.detail ?? res.statusText)
  }
  return body
}

export const api = {
  submitPaymentFailure: (payload) =>
    request('/events/payment_failed', { method: 'POST', body: JSON.stringify(payload) }),

  listDecisions: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
    ).toString()
    return request(`/decisions${qs ? `?${qs}` : ''}`)
  },

  getDecisionDetail: (paymentId) =>
    request(`/decisions/${encodeURIComponent(paymentId)}`),

  getMetricsComparison: () => request('/metrics/comparison'),

  health: () => request('/health'),
}

export { ApiError }