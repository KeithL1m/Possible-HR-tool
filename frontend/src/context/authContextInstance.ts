import { createContext } from 'react'

export interface AuthContextValue {
  isAuthenticated: boolean
  userId: string | null
  orgId: string | null
  role: string | null
  mustChangePassword: boolean
  emailVerified: boolean
  login: (orgSlug: string, email: string, password: string) => Promise<void>
  logout: () => void
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  verifyEmail: (token: string) => Promise<void>
  resetPassword: (token: string, newPassword: string) => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)
