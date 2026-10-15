import { apiClient } from './client'

export type LeaveRequestStatus = 'pending' | 'approved' | 'rejected'

export interface LeaveRequest {
  id: string
  employee_id: string
  leave_type_id: string
  start_date: string
  end_date: string
  reason: string
  status: LeaveRequestStatus
  decided_by: string | null
  decided_at: string | null
}

export interface LeaveRequestInput {
  leave_type_id: string
  start_date: string
  end_date: string
  reason: string
}

export async function listLeaveRequests(status?: LeaveRequestStatus): Promise<LeaveRequest[]> {
  const { data } = await apiClient.get<LeaveRequest[]>('/leave-requests', {
    params: status ? { status } : undefined,
  })
  return data
}

export async function listMyLeaveRequests(): Promise<LeaveRequest[]> {
  const { data } = await apiClient.get<LeaveRequest[]>('/leave-requests/me')
  return data
}

export async function createLeaveRequest(input: LeaveRequestInput): Promise<LeaveRequest> {
  const { data } = await apiClient.post<LeaveRequest>('/leave-requests', input)
  return data
}

export async function approveLeaveRequest(id: string): Promise<LeaveRequest> {
  const { data } = await apiClient.patch<LeaveRequest>(`/leave-requests/${id}/approve`)
  return data
}

export async function rejectLeaveRequest(id: string): Promise<LeaveRequest> {
  const { data } = await apiClient.patch<LeaveRequest>(`/leave-requests/${id}/reject`)
  return data
}

export interface LeaveBalance {
  leave_type_id: string
  leave_type_name: string
  // null for an unlimited leave type — nothing to allocate or run out of.
  allocated: number | null
  used: number
  available: number | null
}

export async function getMyLeaveBalance(): Promise<LeaveBalance[]> {
  const { data } = await apiClient.get<LeaveBalance[]>('/leave-requests/me/balance')
  return data
}
