import { apiClient } from './client'

export interface Organization {
  id: string
  name: string
  slug: string
  overtime_threshold_hours: number
  last_swept_at: string | null
  last_swept_flagged_count: number | null
  created_at: string
}

export interface OrganizationUpdateInput {
  name?: string
  overtime_threshold_hours?: number
}

export async function getMyOrganization(): Promise<Organization> {
  const { data } = await apiClient.get<Organization>('/organizations/me')
  return data
}

export async function updateMyOrganization(input: OrganizationUpdateInput): Promise<Organization> {
  const { data } = await apiClient.patch<Organization>('/organizations/me', input)
  return data
}
