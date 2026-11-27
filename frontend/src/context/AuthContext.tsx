import { useState, type ReactNode } from 'react'
import {
  changePassword as changePasswordRequest,
  login as loginRequest,
  resetPassword as resetPasswordRequest,
  verifyEmail as verifyEmailRequest,
  verifyMfaLogin as verifyMfaLoginRequest,
  type LoginResponse,
} from '../api/auth'
import { clearTokens, getAccessToken, setTokens } from '../api/tokenStorage'
import { AuthContext, type AuthStepResult } from './authContextInstance'

interface JwtClaims {
  sub: string
  org_id: string
  role: string
  must_change_password: boolean
  email_verified: boolean
}

// Decodes the JWT payload client-side purely to read claims for UI purposes
// (role, ids) — this is NOT a security check. The backend independently
// verifies the signature on every request; the frontend just trusts whatever
// token it was given and lets the API reject it if it's invalid or expired.
function decodeJwt(token: string): JwtClaims | null {
  try {
    const payload = token.split('.')[1]
    const decoded = atob(payload.replace(/-/g, '+').replace(/_/g, '/'))
    return JSON.parse(decoded) as JwtClaims
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [claims, setClaims] = useState<JwtClaims | null>(() => {
    const token = getAccessToken()
    return token ? decodeJwt(token) : null
  })

  function applyLoginResponse(resp: LoginResponse): AuthStepResult {
    if (resp.mfa_required) {
      return { mfaRequired: true, mfaChallengeToken: resp.mfa_challenge_token as string }
    }
    setTokens(resp.access_token as string, resp.refresh_token as string)
    setClaims(decodeJwt(resp.access_token as string))
    return { mfaRequired: false }
  }

  async function login(orgSlug: string, email: string, password: string) {
    const resp = await loginRequest(orgSlug, email, password)
    return applyLoginResponse(resp)
  }

  async function completeMfaLogin(mfaChallengeToken: string, code: string, rememberDevice: boolean) {
    const tokens = await verifyMfaLoginRequest(mfaChallengeToken, code, rememberDevice)
    setTokens(tokens.access_token, tokens.refresh_token)
    setClaims(decodeJwt(tokens.access_token))
    return tokens.device_trust_token
  }

  function logout() {
    clearTokens()
    setClaims(null)
    window.location.href = '/login'
  }

  async function changePassword(currentPassword: string, newPassword: string) {
    const tokens = await changePasswordRequest(currentPassword, newPassword)
    setTokens(tokens.access_token, tokens.refresh_token)
    setClaims(decodeJwt(tokens.access_token))
  }

  async function verifyEmail(token: string) {
    const tokens = await verifyEmailRequest(token)
    setTokens(tokens.access_token, tokens.refresh_token)
    setClaims(decodeJwt(tokens.access_token))
  }

  async function resetPassword(token: string, newPassword: string) {
    const resp = await resetPasswordRequest(token, newPassword)
    return applyLoginResponse(resp)
  }

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated: claims !== null,
        userId: claims?.sub ?? null,
        orgId: claims?.org_id ?? null,
        role: claims?.role ?? null,
        mustChangePassword: claims?.must_change_password ?? false,
        emailVerified: claims?.email_verified ?? false,
        login,
        completeMfaLogin,
        logout,
        changePassword,
        verifyEmail,
        resetPassword,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
