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

// Org-wide — every entry the sweep has flagged, regardless of when. Manager/admin only.
export async function listNeedsReviewEntries(): Promise<TimeEntry[]> {
  const { data } = await apiClient.get<TimeEntry[]>('/attendance/needs-review')
  return data
}

export interface SweepResult {
  flagged_count: number
  last_swept_at: string
}

// Admin-only, scoped to the caller's own org — the scheduled job (every 6h)
// does this for every org, but this lets an admin run it on demand.
export async function triggerSweepNow(): Promise<SweepResult> {
  const { data } = await apiClient.post<SweepResult>('/attendance/sweep')
  return data
}

export interface OvertimeReconciliationRow {
  employee_id: string
  employee_name: string
  requested_hours: number
  worked_hours: number
  difference: number
  is_mismatch: boolean
}

// Org-wide — pre-approved overtime vs actually-worked overtime for a week. Manager/admin only.
export async function getOvertimeReconciliation(
  weekStart?: string,
): Promise<OvertimeReconciliationRow[]> {
  const { data } = await apiClient.get<OvertimeReconciliationRow[]>(
    '/attendance/overtime-reconciliation',
    { params: weekStart ? { week_start: weekStart } : undefined },
  )
  return data
}
