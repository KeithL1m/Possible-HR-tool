import axios, { type InternalAxiosRequestConfig } from 'axios'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  // Cookies don't auto-attach to cross-origin requests (the dev frontend
  // and backend are different origins — :5173 vs :8001 — even though both
  // are "localhost") without this.
  withCredentials: true,
})

// A separate, un-intercepted instance for the refresh call itself — it must
// never go through the 401 handling below, or a failed refresh could recurse.
const refreshClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  withCredentials: true,
})

const UNSAFE_METHODS = new Set(['post', 'put', 'patch', 'delete'])

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`))
  return match ? decodeURIComponent(match[1]) : null
}

// Double-submit CSRF token: the backend only enforces this once a client is
// actually cookie-authenticated (see the backend's CSRFMiddleware), so
// attaching it unconditionally here is harmless for the still-current
// header-based flow and is exactly what's needed once cookies take over.
apiClient.interceptors.request.use((config) => {
  if (config.method && UNSAFE_METHODS.has(config.method)) {
    const csrfToken = readCookie('csrf_token')
    if (csrfToken) {
      config.headers['X-CSRF-Token'] = csrfToken
    }
  }
  return config
})

// Endpoints callable without an existing session — a 401 from one of these
// means wrong credentials or an invalid/expired one-time token, not "your
// session expired," so it should never trigger a refresh-and-retry (unlike
// the old Authorization-header check, there's no header to key this off of
// anymore, since the cookie attaches invisibly to every request).
const PUBLIC_PATHS = [
  '/auth/login',
  '/auth/bootstrap',
  '/auth/mfa/verify',
  '/auth/forgot-password',
  '/auth/reset-password',
  '/auth/verify-email',
]

function isPublicPath(url: string | undefined): boolean {
  return Boolean(url) && PUBLIC_PATHS.some((path) => url?.includes(path))
}

async function logoutToLogin(): Promise<void> {
  try {
    // Best-effort — an httpOnly cookie can't be cleared from JS directly,
    // so this is the only way to actually end the session server-side.
    // Redirecting still happens even if this call itself fails.
    await refreshClient.post('/auth/logout')
  } catch {
    // ignore
  }
  if (window.location.pathname !== '/login') {
    window.location.href = '/login'
  }
}

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retried?: boolean
}

// Shared across concurrent 401s so a burst of requests whose access token
// expired at the same moment triggers one /auth/refresh call, not one per
// request.
let refreshPromise: Promise<void> | null = null

async function refreshAccessToken(): Promise<void> {
  // No body needed — the refresh token travels via its own httpOnly cookie,
  // and the response's Set-Cookie headers update the browser's cookies
  // directly, so there's nothing for this function to store locally.
  await refreshClient.post('/auth/refresh')
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config as RetryableConfig | undefined
    const isPublic = isPublicPath(originalRequest?.url)

    if (
      error.response?.status === 401 &&
      !isPublic &&
      originalRequest &&
      !originalRequest._retried
    ) {
      originalRequest._retried = true
      try {
        refreshPromise ??= refreshAccessToken().finally(() => {
          refreshPromise = null
        })
        await refreshPromise
        return apiClient(originalRequest)
      } catch {
        await logoutToLogin()
        return Promise.reject(error)
      }
    }

    if (error.response?.status === 401 && !isPublic) {
      await logoutToLogin()
    }
    return Promise.reject(error)
  },
)
