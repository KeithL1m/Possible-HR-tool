import { createContext } from 'react'

export interface AuthContextValue {
  isAuthenticated: boolean
  userId: string | null
  orgId: string | null
  role: string | null
  login: (orgSlug: string, email: string, password: string) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)
