import axios, { type InternalAxiosRequestConfig } from 'axios'
import { clearTokens, getAccessToken, getRefreshToken, setTokens } from './tokenStorage'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
})

// A separate, un-intercepted instance for the refresh call itself — it must
// never go through the 401 handling below, or a failed refresh could recurse.
const refreshClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
})

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

function logoutToLogin(): void {
  clearTokens()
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
  const refreshToken = getRefreshToken()
  if (!refreshToken) {
    throw new Error('No refresh token available')
  }
  const { data } = await refreshClient.post<{ access_token: string; refresh_token: string }>(
    '/auth/refresh',
    { refresh_token: refreshToken },
  )
  setTokens(data.access_token, data.refresh_token)
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config as RetryableConfig | undefined
    // Only treat this as "session expired" if the failed request was actually
    // authenticated — a 401 from /auth/login itself just means wrong credentials.
    const wasAuthenticated = Boolean(originalRequest?.headers?.Authorization)

    if (error.response?.status === 401 && wasAuthenticated && originalRequest && !originalRequest._retried) {
      originalRequest._retried = true
      try {
        refreshPromise ??= refreshAccessToken().finally(() => {
          refreshPromise = null
        })
        await refreshPromise
        // The request interceptor re-reads the (now refreshed) access token
        // from storage, so no need to set the header here.
        return apiClient(originalRequest)
      } catch {
        logoutToLogin()
        return Promise.reject(error)
      }
    }

    if (error.response?.status === 401 && wasAuthenticated) {
      logoutToLogin()
    }
    return Promise.reject(error)
  },
)
