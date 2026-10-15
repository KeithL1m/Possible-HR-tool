import { apiClient } from './client'

export interface LeaveTypeConfig {
  id: string
  name: string
  // null = unlimited, no annual allotment to track.
  default_days_per_year: number | null
  created_at: string
}

export interface LeaveTypeInput {
  name?: string
  default_days_per_year?: number | null
}

export async function listLeaveTypes(): Promise<LeaveTypeConfig[]> {
  const { data } = await apiClient.get<LeaveTypeConfig[]>('/leave-types')
  return data
}

export async function createLeaveType(input: Required<LeaveTypeInput>): Promise<LeaveTypeConfig> {
  const { data } = await apiClient.post<LeaveTypeConfig>('/leave-types', input)
  return data
}

export async function updateLeaveType(id: string, input: LeaveTypeInput): Promise<LeaveTypeConfig> {
  const { data } = await apiClient.patch<LeaveTypeConfig>(`/leave-types/${id}`, input)
  return data
}

export async function deleteLeaveType(id: string): Promise<void> {
  await apiClient.delete(`/leave-types/${id}`)
}

export interface LeaveTypeOverride {
  leave_type_id: string
  leave_type_name: string
  days_per_year: number | null
  is_override: boolean
}

export async function listEmployeeLeaveOverrides(employeeId: string): Promise<LeaveTypeOverride[]> {
  const { data } = await apiClient.get<LeaveTypeOverride[]>(
    `/employees/${employeeId}/leave-overrides`,
  )
  return data
}

export async function setEmployeeLeaveOverride(
  employeeId: string,
  leaveTypeId: string,
  daysPerYear: number | null,
): Promise<void> {
  await apiClient.put(`/employees/${employeeId}/leave-overrides/${leaveTypeId}`, {
    days_per_year: daysPerYear,
  })
}

export async function clearEmployeeLeaveOverride(
  employeeId: string,
  leaveTypeId: string,
): Promise<void> {
  await apiClient.delete(`/employees/${employeeId}/leave-overrides/${leaveTypeId}`)
}
