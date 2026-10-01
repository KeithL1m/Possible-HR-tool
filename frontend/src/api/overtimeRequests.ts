import { apiClient } from './client'

export type OvertimeRequestStatus = 'pending' | 'approved' | 'rejected'

export interface OvertimeRequest {
  id: string
  employee_id: string
  date: string
  expected_hours: number
  reason: string
  status: OvertimeRequestStatus
  decided_by: string | null
  decided_at: string | null
}

export interface OvertimeRequestInput {
  date: string
  expected_hours: number
  reason: string
}

export async function listOvertimeRequests(status?: OvertimeRequestStatus): Promise<OvertimeRequest[]> {
  const { data } = await apiClient.get<OvertimeRequest[]>('/overtime-requests', {
    params: status ? { status } : undefined,
  })
  return data
}

export async function listMyOvertimeRequests(): Promise<OvertimeRequest[]> {
  const { data } = await apiClient.get<OvertimeRequest[]>('/overtime-requests/me')
  return data
}

export async function createOvertimeRequest(input: OvertimeRequestInput): Promise<OvertimeRequest> {
  const { data } = await apiClient.post<OvertimeRequest>('/overtime-requests', input)
  return data
}

export async function approveOvertimeRequest(id: string): Promise<OvertimeRequest> {
  const { data } = await apiClient.patch<OvertimeRequest>(`/overtime-requests/${id}/approve`)
  return data
}

export async function rejectOvertimeRequest(id: string): Promise<OvertimeRequest> {
  const { data } = await apiClient.patch<OvertimeRequest>(`/overtime-requests/${id}/reject`)
  return data
}
