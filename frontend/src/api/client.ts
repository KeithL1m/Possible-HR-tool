import axios from 'axios'
import { clearTokens, getAccessToken } from './tokenStorage'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
})

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    // Only treat this as "session expired" if the failed request was actually
    // authenticated — a 401 from /auth/login itself just means wrong credentials.
    const wasAuthenticated = Boolean(error.config?.headers?.Authorization)
    if (error.response?.status === 401 && wasAuthenticated) {
      clearTokens()
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)
