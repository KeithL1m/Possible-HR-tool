import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  clockIn,
  clockOut,
  getMyTimesheet,
  listMyEntries,
} from '../api/attendance'
import { listEmployees } from '../api/employees'
import {
  approveOvertimeRequest,
  listMyOvertimeRequests,
  listOvertimeRequests,
  rejectOvertimeRequest,
} from '../api/overtimeRequests'
import { PageHeader } from '../components/PageHeader'
import { RequestOvertimeModal } from '../components/RequestOvertimeModal'
import { useAuth } from '../context/useAuth'
import { useNow } from '../hooks/useNow'
import { formatDate } from '../lib/formatDate'
import { formatDurationBetween, formatDurationHours, formatEntryDate, formatTime, formatWeekday } from '../lib/formatTime'
import { addDays, mondayOf, todayDateString } from '../lib/weekUtils'

export default function Attendance() {
  const { role } = useAuth()
  const canManage = role === 'admin' || role === 'manager'
  const queryClient = useQueryClient()
  const now = useNow()
  const [showRequestModal, setShowRequestModal] = useState(false)

  // A fixed reference point for the component's lifetime, not a derived value
  // that should be recomputed on every render — hence useState's lazy
  // initializer (runs once) rather than reading Date.now() during render.
  const [fourteenDaysAgo] = useState(() => new Date(Date.now() - 14 * 86400000).toISOString().slice(0, 10))
  // Which week's timesheet is being viewed — independent of Recent Entries
  // below, which always shows the last 14 days regardless of this.
  const [weekStart, setWeekStart] = useState(() => mondayOf(todayDateString()))
  const isCurrentWeek = weekStart === mondayOf(todayDateString())

  const entriesQuery = useQuery({
    queryKey: ['attendance-entries'],
    queryFn: () => listMyEntries(fourteenDaysAgo),
  })
  const timesheetQuery = useQuery({
    queryKey: ['attendance-timesheet', weekStart],
    queryFn: () => getMyTimesheet(weekStart),
  })
  const overtimeQuery = useQuery({
    queryKey: ['overtime-requests', { scope: canManage ? 'org' : 'me' }],
    queryFn: () => (canManage ? listOvertimeRequests() : listMyOvertimeRequests()),
  })
  const employeesQuery = useQuery({
    queryKey: ['employees'],
    queryFn: listEmployees,
    enabled: canManage,
  })

  const entries = entriesQuery.data ?? []
  const openEntry = entries.find((e) => e.clock_out === null)
  const timesheet = timesheetQuery.data
  const overtimeRequests = overtimeQuery.data ?? []
  const employeeById = new Map((employeesQuery.data ?? []).map((e) => [e.id, e]))

  const clockInMutation = useMutation({
    mutationFn: clockIn,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['attendance-entries'] })
      queryClient.invalidateQueries({ queryKey: ['attendance-timesheet'] })
    },
  })
  const clockOutMutation = useMutation({
    mutationFn: clockOut,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['attendance-entries'] })
      queryClient.invalidateQueries({ queryKey: ['attendance-timesheet'] })
    },
  })

  const decisionMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: 'approve' | 'reject' }) =>
      decision === 'approve' ? approveOvertimeRequest(id) : rejectOvertimeRequest(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['overtime-requests'] }),
  })

  const maxDayHours = Math.max(1, ...(timesheet?.days.map((d) => d.hours) ?? [0]))

  return (
    <>
      <PageHeader title="Attendance">
        <button type="button" className="btn-primary" onClick={() => setShowRequestModal(true)}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Request Overtime
        </button>
      </PageHeader>

      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        {/* Week navigation */}
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '16px 20px', display: 'flex', alignItems: 'center', gap: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <button
              type="button"
              aria-label="Previous week"
              onClick={() => setWeekStart((prev) => addDays(prev, -7))}
              style={{ background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 8, width: 44, height: 44, display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', color: 'var(--text-primary)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M15 18l-6-6 6-6" />
              </svg>
            </button>
            <label>
              <span className="sr-only">Pick a week</span>
              <input
                type="date"
                value={weekStart}
                onChange={(e) => e.target.value && setWeekStart(mondayOf(e.target.value))}
                style={{ border: '1px solid var(--border)', borderRadius: 8, padding: '10px 14px', fontSize: 16, fontFamily: 'inherit', fontWeight: 600, color: 'var(--text-primary)', height: 44, boxSizing: 'border-box' }}
              />
            </label>
            <button
              type="button"
              aria-label="Next week"
              onClick={() => setWeekStart((prev) => addDays(prev, 7))}
              style={{ background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 8, width: 44, height: 44, display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', color: 'var(--text-primary)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M9 18l6-6-6-6" />
              </svg>
            </button>
          </div>

          {timesheet && (
            <div style={{ fontSize: 16, fontWeight: 600 }}>
              {isCurrentWeek ? 'This week' : 'Week of'}
              <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>
                {' '}
                · {formatDate(timesheet.week_start)} – {formatDate(timesheet.week_end)}
              </span>
            </div>
          )}

          {!isCurrentWeek && (
            <button
              type="button"
              className="ghost-btn"
              style={{ height: 44, fontSize: 14, padding: '0 18px' }}
              onClick={() => setWeekStart(mondayOf(todayDateString()))}
            >
              Jump to Today
            </button>
          )}
        </div>

        {/* Clock status */}
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px', display: 'flex', alignItems: 'center', gap: 20 }}>
          <div
            style={{
              width: 52,
              height: 52,
              borderRadius: '50%',
              background: openEntry ? 'var(--success-bg)' : 'var(--neutral-bg)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke={openEntry ? 'var(--success-text)' : 'var(--text-secondary)'} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 7v5l3 2" />
            </svg>
          </div>
          <div style={{ flexGrow: 1 }}>
            {openEntry ? (
              <>
                <div style={{ fontSize: 16, fontWeight: 600 }}>Clocked in since {formatTime(openEntry.clock_in)}</div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 }}>
                  {formatDurationBetween(openEntry.clock_in, now.toISOString())} so far today
                </div>
              </>
            ) : (
              <>
                <div style={{ fontSize: 16, fontWeight: 600 }}>You're clocked out</div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 }}>Clock in to start tracking today's hours.</div>
              </>
            )}
          </div>
          <button
            type="button"
            onClick={() => (openEntry ? clockOutMutation.mutate() : clockInMutation.mutate())}
            disabled={clockInMutation.isPending || clockOutMutation.isPending}
            className="btn-primary"
            style={{ padding: '12px 24px' }}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="4" y="4" width="16" height="16" rx="2" />
            </svg>
            {openEntry ? 'Clock Out' : 'Clock In'}
          </button>
        </div>

        <div style={{ display: 'flex', gap: 20 }}>
          {/* Weekly timesheet */}
          <div style={{ flex: 1.4, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 24px', display: 'flex', flexDirection: 'column' }}>
            <h2 style={{ fontSize: 15, marginBottom: 14 }}>Weekly Timesheet</h2>
            {!timesheet && <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>}
            {timesheet && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {timesheet.days.map((day) => {
                  const isToday = day.date === now.toISOString().slice(0, 10)
                  const isInProgress = isToday && Boolean(openEntry)
                  return (
                    <div key={day.date}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                        <span style={day.hours === 0 ? { color: 'var(--text-secondary)' } : undefined}>
                          {formatWeekday(day.date)}
                          {isInProgress && <em style={{ fontStyle: 'normal', color: 'var(--text-secondary)' }}> (in progress)</em>}
                        </span>
                        <span style={{ color: 'var(--text-secondary)' }}>{day.hours === 0 ? '—' : formatDurationHours(day.hours)}</span>
                      </div>
                      <div style={{ height: 6, background: 'var(--neutral-bg)', borderRadius: 999 }}>
                        <div
                          style={{
                            height: '100%',
                            width: `${(day.hours / maxDayHours) * 100}%`,
                            background: isInProgress ? 'var(--accent-soft)' : 'var(--accent)',
                            border: isInProgress ? '1px dashed var(--accent)' : undefined,
                            boxSizing: 'border-box',
                            borderRadius: 999,
                          }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Summary */}
          <div style={{ flex: 1, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 24px', display: 'flex', flexDirection: 'column', gap: 16 }}>
            <h2 style={{ fontSize: 15 }}>{isCurrentWeek ? 'This Week' : `Week of ${formatDate(weekStart)}`}</h2>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Regular Hours</div>
              <div style={{ fontFamily: 'var(--font-heading)', fontSize: 28, fontWeight: 700 }}>{timesheet ? timesheet.regular_hours.toFixed(1) : '—'}</div>
            </div>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Overtime Hours</div>
              <div style={{ fontFamily: 'var(--font-heading)', fontSize: 28, fontWeight: 700, color: 'var(--warn-text)' }}>{timesheet ? timesheet.overtime_hours.toFixed(1) : '—'}</div>
            </div>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Total Hours</div>
              <div style={{ fontFamily: 'var(--font-heading)', fontSize: 28, fontWeight: 700 }}>{timesheet ? timesheet.total_hours.toFixed(1) : '—'}</div>
            </div>
          </div>
        </div>

        {/* Recent entries */}
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden', flexGrow: 1, minHeight: 280, display: 'flex', flexDirection: 'column' }}>
          <div style={{ padding: '16px 16px 0', flexShrink: 0 }}>
            <h2 style={{ fontSize: 15, padding: '0 4px 12px' }}>Recent Entries</h2>
          </div>
          <div style={{ overflow: 'auto', flexGrow: 1 }}>
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Clock In</th>
                <th>Clock Out</th>
                <th>Duration</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td style={{ fontWeight: 600 }}>{formatEntryDate(entry.clock_in)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{formatTime(entry.clock_in)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{entry.clock_out ? formatTime(entry.clock_out) : '—'}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>
                    {entry.clock_out ? formatDurationBetween(entry.clock_in, entry.clock_out) : 'In progress'}
                  </td>
                  <td style={{ textAlign: 'right' }}>{entry.needs_review && <span className="badge warn">Needs review</span>}</td>
                </tr>
              ))}
              {entries.length === 0 && !entriesQuery.isLoading && (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                    No attendance history in the last 14 days.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          </div>
          <div style={{ flexShrink: 0, borderTop: '1px solid var(--border)', padding: '12px 16px', fontSize: 13, color: 'var(--text-secondary)' }}>
            Last 14 days
          </div>
        </div>

        {/* Overtime requests */}
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden', minHeight: 240 }}>
          <div style={{ padding: '16px 16px 0' }}>
            <h2 style={{ fontSize: 15, padding: '0 4px 12px' }}>{canManage ? 'Overtime Requests' : 'My Overtime Requests'}</h2>
          </div>
          <table>
            <thead>
              <tr>
                {canManage && <th>Employee</th>}
                <th>Date</th>
                <th>Hours</th>
                <th>Reason</th>
                <th>Status</th>
                {canManage && <th></th>}
              </tr>
            </thead>
            <tbody>
              {overtimeRequests.map((req) => {
                const employee = employeeById.get(req.employee_id)
                return (
                  <tr key={req.id}>
                    {canManage && (
                      <td style={{ fontWeight: 600 }}>{employee ? `${employee.first_name} ${employee.last_name}` : req.employee_id}</td>
                    )}
                    <td style={{ color: 'var(--text-secondary)' }}>{formatDate(req.date)}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{req.expected_hours} hrs</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{req.reason}</td>
                    <td>
                      <span className={`badge ${req.status === 'pending' ? 'warn' : req.status === 'approved' ? 'success' : 'neutral'}`}>
                        {req.status[0].toUpperCase() + req.status.slice(1)}
                      </span>
                    </td>
                    {canManage && (
                      <td style={{ textAlign: 'right' }}>
                        {req.status === 'pending' && (
                          <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end' }}>
                            <button
                              type="button"
                              className="icon-btn-sm"
                              style={{ background: 'var(--accent)', color: '#fff' }}
                              disabled={decisionMutation.isPending}
                              onClick={() => decisionMutation.mutate({ id: req.id, decision: 'approve' })}
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              className="icon-btn-sm"
                              style={{ background: 'var(--surface)', color: 'var(--text-secondary)', borderColor: 'var(--border)' }}
                              disabled={decisionMutation.isPending}
                              onClick={() => decisionMutation.mutate({ id: req.id, decision: 'reject' })}
                            >
                              Reject
                            </button>
                          </div>
                        )}
                      </td>
                    )}
                  </tr>
                )
              })}
              {overtimeRequests.length === 0 && !overtimeQuery.isLoading && (
                <tr>
                  <td colSpan={canManage ? 6 : 4} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                    No overtime requests yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </main>

      {showRequestModal && (
        <RequestOvertimeModal
          onClose={() => setShowRequestModal(false)}
          onCreated={() => {
            queryClient.invalidateQueries({ queryKey: ['overtime-requests'] })
            setShowRequestModal(false)
          }}
        />
      )}
    </>
  )
}
