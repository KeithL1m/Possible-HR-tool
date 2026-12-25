import { createContext } from 'react'

// A login or password-reset either succeeds outright, or — if the account
// has MFA enabled — hands back a challenge token the caller must complete
// via completeMfaLogin before a real session exists.
export type AuthStepResult =
  | { mfaRequired: false }
  | { mfaRequired: true; mfaChallengeToken: string }

export interface AuthContextValue {
  isAuthenticated: boolean
  // True only during the initial GET /auth/me check on app load — the
  // httpOnly cookie can't be read synchronously the way the old localStorage
  // JWT decode could, so isAuthenticated isn't known until this resolves.
  isLoading: boolean
  userId: string | null
  orgId: string | null
  role: string | null
  mustChangePassword: boolean
  emailVerified: boolean
  login: (orgSlug: string, email: string, password: string) => Promise<AuthStepResult>
  // Resolves with the new device-trust token when rememberDevice succeeded
  // and the server issued one — null otherwise. The caller decides whether
  // and where to persist it (it needs the org/email to key it correctly,
  // which this context doesn't track long-term).
  completeMfaLogin: (
    mfaChallengeToken: string,
    code: string,
    rememberDevice: boolean,
  ) => Promise<string | null>
  logout: () => void
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  verifyEmail: (token: string) => Promise<void>
  resetPassword: (token: string, newPassword: string) => Promise<AuthStepResult>
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)
