import { createContext } from 'react'

// A login or password-reset either succeeds outright, or — if the account
// has MFA enabled — hands back a challenge token the caller must complete
// via completeMfaLogin before a real session exists.
export type AuthStepResult =
  | { mfaRequired: false }
  | { mfaRequired: true; mfaChallengeToken: string }

export interface AuthContextValue {
  isAuthenticated: boolean
  userId: string | null
  orgId: string | null
  role: string | null
  mustChangePassword: boolean
  emailVerified: boolean
  login: (orgSlug: string, email: string, password: string) => Promise<AuthStepResult>
  completeMfaLogin: (mfaChallengeToken: string, code: string) => Promise<void>
  logout: () => void
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  verifyEmail: (token: string) => Promise<void>
  resetPassword: (token: string, newPassword: string) => Promise<AuthStepResult>
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)
