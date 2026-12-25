import { useEffect, useState, type ReactNode } from 'react'
import {
  changePassword as changePasswordRequest,
  getMe,
  login as loginRequest,
  logout as logoutRequest,
  resetPassword as resetPasswordRequest,
  verifyEmail as verifyEmailRequest,
  verifyMfaLogin as verifyMfaLoginRequest,
  type CurrentUser,
  type LoginResponse,
} from '../api/auth'
import { AuthContext, type AuthStepResult } from './authContextInstance'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null)
  // Resolved once on mount via GET /auth/me — there's no synchronous way to
  // know the session state up front anymore now that the token lives in an
  // httpOnly cookie instead of a localStorage JWT this context used to
  // decode directly.
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    getMe()
      .then((user) => {
        if (!cancelled) setCurrentUser(user)
      })
      .catch(() => {
        if (!cancelled) setCurrentUser(null)
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function refreshCurrentUser(): Promise<void> {
    setCurrentUser(await getMe())
  }

  function applyLoginResponse(resp: LoginResponse): AuthStepResult {
    if (resp.mfa_required) {
      return { mfaRequired: true, mfaChallengeToken: resp.mfa_challenge_token as string }
    }
    return { mfaRequired: false }
  }

  async function login(orgSlug: string, email: string, password: string) {
    const resp = await loginRequest(orgSlug, email, password)
    if (!resp.mfa_required) {
      await refreshCurrentUser()
    }
    return applyLoginResponse(resp)
  }

  async function completeMfaLogin(mfaChallengeToken: string, code: string, rememberDevice: boolean) {
    const tokens = await verifyMfaLoginRequest(mfaChallengeToken, code, rememberDevice)
    await refreshCurrentUser()
    return tokens.device_trust_token
  }

  async function logout() {
    try {
      await logoutRequest()
    } catch {
      // best-effort — the redirect below matters more than this succeeding
    }
    setCurrentUser(null)
    window.location.href = '/login'
  }

  async function changePassword(currentPassword: string, newPassword: string) {
    await changePasswordRequest(currentPassword, newPassword)
    await refreshCurrentUser()
  }

  async function verifyEmail(token: string) {
    await verifyEmailRequest(token)
    await refreshCurrentUser()
  }

  async function resetPassword(token: string, newPassword: string) {
    const resp = await resetPasswordRequest(token, newPassword)
    if (!resp.mfa_required) {
      await refreshCurrentUser()
    }
    return applyLoginResponse(resp)
  }

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated: currentUser !== null,
        isLoading,
        userId: currentUser?.user_id ?? null,
        orgId: currentUser?.org_id ?? null,
        role: currentUser?.role ?? null,
        mustChangePassword: currentUser?.must_change_password ?? false,
        emailVerified: currentUser?.email_verified ?? false,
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
