import { apiClient } from './client'

export type UserRole = 'admin' | 'manager' | 'employee'

export interface AppUser {
  id: string
  email: string
  role: UserRole
  is_active: boolean
  must_change_password: boolean
  mfa_enabled: boolean
  created_at: string
}

export interface UserCreateInput {
  email: string
  role: UserRole
  employee_id?: string | null
}

export interface UserUpdateInput {
  is_active?: boolean
}

export async function listUsers(): Promise<AppUser[]> {
  const { data } = await apiClient.get<AppUser[]>('/users')
  return data
}

// The temp password is no longer returned here — it's emailed directly to
// the new user now that real delivery works, rather than also traveling
// through the API response.
export async function createUser(input: UserCreateInput): Promise<AppUser> {
  const { data } = await apiClient.post<AppUser>('/users', input)
  return data
}

export async function updateUser(id: string, input: UserUpdateInput): Promise<AppUser> {
  const { data } = await apiClient.patch<AppUser>(`/users/${id}`, input)
  return data
}

// For the "lost device and lost recovery codes" dead end — an admin can
// force-disable MFA on someone else's account without needing their
// password, unlike the self-service disable flow on the Profile page.
export async function adminDisableMfa(id: string): Promise<AppUser> {
  const { data } = await apiClient.post<AppUser>(`/users/${id}/mfa/disable`)
  return data
}
