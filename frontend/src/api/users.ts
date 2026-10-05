import { apiClient } from './client'

export type UserRole = 'admin' | 'manager' | 'employee'

export interface AppUser {
  id: string
  email: string
  role: UserRole
  is_active: boolean
  must_change_password: boolean
  created_at: string
}

export interface UserCreateInput {
  email: string
  role: UserRole
  employee_id?: string | null
}

export interface UserCreateResponse {
  user: AppUser
  temporary_password: string
}

export interface UserUpdateInput {
  is_active?: boolean
}

export async function listUsers(): Promise<AppUser[]> {
  const { data } = await apiClient.get<AppUser[]>('/users')
  return data
}

export async function createUser(input: UserCreateInput): Promise<UserCreateResponse> {
  const { data } = await apiClient.post<UserCreateResponse>('/users', input)
  return data
}

export async function updateUser(id: string, input: UserUpdateInput): Promise<AppUser> {
  const { data } = await apiClient.patch<AppUser>(`/users/${id}`, input)
  return data
}
