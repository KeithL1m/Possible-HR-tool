import { apiClient } from './client'
import { getDeviceTrustToken } from './tokenStorage'

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  // Only present when this call just established new "remember this
  // device" trust (remember_device: true on the mfa/verify call).
  device_trust_token: string | null
}

// Either a real token pair (mfa_required: false) or, when the account has
// MFA enabled, a short-lived challenge token — the caller must still submit
// a code to /auth/mfa/verify before a real session exists.
export interface LoginResponse {
  mfa_required: boolean
  access_token: string | null
  refresh_token: string | null
  token_type: string
  mfa_challenge_token: string | null
}

export async function login(
  orgSlug: string,
  email: string,
  password: string,
): Promise<LoginResponse> {
  const { data } = await apiClient.post<LoginResponse>('/auth/login', {
    org_slug: orgSlug,
    email,
    password,
    device_trust_token: getDeviceTrustToken(orgSlug, email),
  })
  return data
}

export async function verifyMfaLogin(
  mfaChallengeToken: string,
  code: string,
  rememberDevice: boolean,
): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/auth/mfa/verify', {
    mfa_challenge_token: mfaChallengeToken,
    code,
    remember_device: rememberDevice,
  })
  return data
}

// Re-checks the current user's own password without issuing new tokens — used
// as a step-up confirmation before revealing sensitive data, not for login.
// Throws (via axios) on a wrong password, same as any other failed request.
export async function verifyPassword(password: string): Promise<void> {
  await apiClient.post('/auth/verify-password', { password })
}

// Returns a fresh token pair with must_change_password cleared, since that
// flag is baked into the JWT itself.
export async function changePassword(currentPassword: string, newPassword: string): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/auth/change-password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
  return data
}

// Always resolves (204), whether or not the org/email actually exists — the
// API intentionally never reveals which, so the UI should show one generic
// message regardless.
export async function forgotPassword(orgSlug: string, email: string): Promise<void> {
  await apiClient.post('/auth/forgot-password', { org_slug: orgSlug, email })
}

export async function resetPassword(token: string, newPassword: string): Promise<LoginResponse> {
  const { data } = await apiClient.post<LoginResponse>('/auth/reset-password', {
    token,
    new_password: newPassword,
  })
  return data
}

// Returns a fresh token pair with email_verified set, since that flag is
// baked into the JWT itself.
export async function verifyEmail(token: string): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/auth/verify-email', { token })
  return data
}

export async function resendVerification(): Promise<void> {
  await apiClient.post('/auth/resend-verification')
}

// Revokes every access/refresh token issued before now for the current
// account, including the one used to make this call — the caller's own
// session dies too, not just other devices'.
export async function logoutEverywhere(): Promise<void> {
  await apiClient.post('/auth/logout-everywhere')
}

// What AuthContext used to get by decoding the access token JWT client-side
// — now a real endpoint, since an httpOnly cookie can't be read by JS.
export interface CurrentUser {
  user_id: string
  org_id: string
  role: string
  must_change_password: boolean
  email_verified: boolean
}

export async function getMe(): Promise<CurrentUser> {
  const { data } = await apiClient.get<CurrentUser>('/auth/me')
  return data
}

// Clears the httpOnly auth cookies server-side — JS can't clear them
// directly. Ordinary (single-device) logout; see logoutEverywhere above for
// the "all devices" version.
export async function logout(): Promise<void> {
  await apiClient.post('/auth/logout')
}
