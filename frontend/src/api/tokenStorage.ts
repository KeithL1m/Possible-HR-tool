const ACCESS_TOKEN_KEY = 'hr_tool_access_token'
const REFRESH_TOKEN_KEY = 'hr_tool_refresh_token'

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

export function setTokens(accessToken: string, refreshToken: string): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, accessToken)
  localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken)
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
}

// "Remember this device" tokens are kept separately from the access/refresh
// pair above, and keyed per org+email — multiple accounts can be trusted on
// the same browser (e.g. the test accounts in this app) without colliding,
// and this survives logout() clearing the session tokens.
function deviceTrustKey(orgSlug: string, email: string): string {
  return `hr_tool_device_trust:${orgSlug}:${email.toLowerCase()}`
}

export function getDeviceTrustToken(orgSlug: string, email: string): string | null {
  return localStorage.getItem(deviceTrustKey(orgSlug, email))
}

export function setDeviceTrustToken(orgSlug: string, email: string, token: string): void {
  localStorage.setItem(deviceTrustKey(orgSlug, email), token)
}
