import { apiClient } from './client'

export interface TimeEntry {
  id: string
  employee_id: string
  clock_in: string
  clock_out: string | null
  needs_review: boolean
}

export interface TimesheetDay {
  date: string
  hours: number
}

export interface Timesheet {
  week_start: string
  week_end: string
  days: TimesheetDay[]
  regular_hours: number
  overtime_hours: number
  total_hours: number
}

export async function clockIn(): Promise<TimeEntry> {
  const { data } = await apiClient.post<TimeEntry>('/attendance/clock-in')
  return data
}

export async function clockOut(): Promise<TimeEntry> {
  const { data } = await apiClient.post<TimeEntry>('/attendance/clock-out')
  return data
}

export async function listMyEntries(start?: string): Promise<TimeEntry[]> {
  const { data } = await apiClient.get<TimeEntry[]>('/attendance/me', {
    params: start ? { start } : undefined,
  })
  return data
}

export async function getMyTimesheet(weekStart?: string): Promise<Timesheet> {
  const { data } = await apiClient.get<Timesheet>('/attendance/me/timesheet', {
    params: weekStart ? { week_start: weekStart } : undefined,
  })
  return data
}

// Org-wide — every employee currently clocked in. Manager/admin only.
export async function listActiveEntries(): Promise<TimeEntry[]> {
  const { data } = await apiClient.get<TimeEntry[]>('/attendance/active')
  return data
}
