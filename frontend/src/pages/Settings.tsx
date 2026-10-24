import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate } from 'react-router-dom'
import { listNeedsReviewEntries, triggerSweepNow } from '../api/attendance'
import { listEmployees } from '../api/employees'
import {
  createLeaveType,
  deleteLeaveType,
  listLeaveTypes,
  updateLeaveType,
  type LeaveTypeConfig,
} from '../api/leaveTypes'
import { getMyOrganization, updateMyOrganization, type Organization } from '../api/organizations'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { useNow } from '../hooks/useNow'
import { formatRelativeTime } from '../lib/formatActivity'
import { formatDurationBetween, formatEntryDate, formatTime } from '../lib/formatTime'
import { getErrorMessage } from '../lib/getErrorMessage'

const labelStyle: CSSProperties = { fontSize: 13, fontWeight: 600 }
const inputStyle: CSSProperties = {
  display: 'block',
  width: '100%',
  marginTop: 6,
  padding: '10px 12px',
  border: '1px solid var(--border)',
  borderRadius: 8,
  fontSize: 14,
  fontFamily: 'inherit',
  boxSizing: 'border-box',
}

function OrganizationSettingsForm({ organization }: { organization: Organization }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(organization.name)
  const [overtimeThresholdHours, setOvertimeThresholdHours] = useState(
    String(organization.overtime_threshold_hours),
  )
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      updateMyOrganization({
        name,
        overtime_threshold_hours: Number(overtimeThresholdHours),
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(['organization'], updated)
      setSaved(true)
    },
    onError: (err) => setError(getErrorMessage(err, 'Could not save changes — check the fields and try again.')),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px', maxWidth: 680 }}>
      <h2 style={{ fontSize: 15 }}>Organization</h2>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4, marginBottom: 18 }}>
        These settings apply to everyone in your workspace.
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {error && <div className="badge warn">{error}</div>}
        {saved && <div className="badge success" style={{ alignSelf: 'flex-start' }}>Settings saved</div>}

        <label style={labelStyle}>
          Organization Name
          <input
            required
            value={name}
            onChange={(e) => {
              setName(e.target.value)
              setSaved(false)
            }}
            style={inputStyle}
          />
        </label>

        <div>
          <div style={labelStyle}>Workspace URL</div>
          <div style={{ marginTop: 6, padding: '10px 12px', border: '1px solid var(--border)', borderRadius: 8, background: 'var(--neutral-bg)', color: 'var(--text-secondary)', fontSize: 14 }}>
            {organization.slug}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
            Contact support to change your workspace URL.
          </div>
        </div>

        <div>
          <label style={labelStyle}>
            Overtime Threshold (hours / week)
            <input
              required
              type="number"
              min={1}
              max={168}
              value={overtimeThresholdHours}
              onChange={(e) => {
                setOvertimeThresholdHours(e.target.value)
                setSaved(false)
              }}
              style={{ ...inputStyle, width: 160 }}
            />
          </label>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 6 }}>
            Hours worked beyond this in a single week count as overtime on employee timesheets.
          </div>
        </div>

        <div>
          <button type="submit" disabled={mutation.isPending} className="btn-primary">
            {mutation.isPending ? 'Saving…' : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  )
}

function LeaveTypeRow({ leaveType }: { leaveType: LeaveTypeConfig }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(leaveType.name)
  const [unlimited, setUnlimited] = useState(leaveType.default_days_per_year === null)
  const [daysPerYear, setDaysPerYear] = useState(
    leaveType.default_days_per_year === null ? '' : String(leaveType.default_days_per_year),
  )
  const [error, setError] = useState<string | null>(null)

  const saveMutation = useMutation({
    mutationFn: () =>
      updateLeaveType(leaveType.id, {
        name,
        default_days_per_year: unlimited ? null : Number(daysPerYear),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['leave-types'] }),
    onError: (err) => setError(getErrorMessage(err, 'Could not save this leave type.')),
  })

  const deleteMutation = useMutation({
    mutationFn: () => deleteLeaveType(leaveType.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['leave-types'] }),
    onError: (err) =>
      setError(getErrorMessage(err, 'Could not delete this leave type — it may be in use.')),
  })

  return (
    <tr>
      <td>
        <input value={name} onChange={(e) => setName(e.target.value)} style={{ ...inputStyle, width: 180, margin: 0 }} />
      </td>
      <td>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
          <input
            type="checkbox"
            checked={unlimited}
            onChange={(e) => setUnlimited(e.target.checked)}
          />
          Unlimited
        </label>
      </td>
      <td>
        {!unlimited && (
          <input
            type="number"
            min={0}
            max={365}
            value={daysPerYear}
            onChange={(e) => setDaysPerYear(e.target.value)}
            style={{ ...inputStyle, width: 90, margin: 0 }}
          />
        )}
      </td>
      <td style={{ textAlign: 'right' }}>
        <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end' }}>
          <button
            type="button"
            className="ghost-btn"
            style={{ padding: '4px 10px', fontSize: 12 }}
            disabled={saveMutation.isPending || !name || (!unlimited && !daysPerYear)}
            onClick={() => {
              setError(null)
              saveMutation.mutate()
            }}
          >
            Save
          </button>
          <button
            type="button"
            className="ghost-btn"
            style={{ padding: '4px 10px', fontSize: 12 }}
            disabled={deleteMutation.isPending}
            onClick={() => {
              setError(null)
              deleteMutation.mutate()
            }}
          >
            Delete
          </button>
        </div>
        {error && <div style={{ fontSize: 11, color: 'var(--warn-text)', marginTop: 4 }}>{error}</div>}
      </td>
    </tr>
  )
}

function AddLeaveTypeRow() {
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [unlimited, setUnlimited] = useState(false)
  const [daysPerYear, setDaysPerYear] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      createLeaveType({ name, default_days_per_year: unlimited ? null : Number(daysPerYear) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['leave-types'] })
      setName('')
      setUnlimited(false)
      setDaysPerYear('')
    },
    onError: (err) => setError(getErrorMessage(err, 'Could not add this leave type.')),
  })

  return (
    <tr>
      <td>
        <input
          placeholder="e.g. Marriage Leave"
          value={name}
          onChange={(e) => setName(e.target.value)}
          style={{ ...inputStyle, width: 180, margin: 0 }}
        />
      </td>
      <td>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
          <input type="checkbox" checked={unlimited} onChange={(e) => setUnlimited(e.target.checked)} />
          Unlimited
        </label>
      </td>
      <td>
        {!unlimited && (
          <input
            type="number"
            min={0}
            max={365}
            value={daysPerYear}
            onChange={(e) => setDaysPerYear(e.target.value)}
            style={{ ...inputStyle, width: 90, margin: 0 }}
          />
        )}
      </td>
      <td style={{ textAlign: 'right' }}>
        <button
          type="button"
          className="btn-primary"
          style={{ padding: '6px 14px', fontSize: 12 }}
          disabled={mutation.isPending || !name || (!unlimited && !daysPerYear)}
          onClick={() => {
            setError(null)
            mutation.mutate()
          }}
        >
          Add
        </button>
        {error && <div style={{ fontSize: 11, color: 'var(--warn-text)', marginTop: 4 }}>{error}</div>}
      </td>
    </tr>
  )
}

function LeaveTypesManager() {
  const leaveTypesQuery = useQuery({ queryKey: ['leave-types'], queryFn: listLeaveTypes })
  const leaveTypes = leaveTypesQuery.data ?? []

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px' }}>
      <h2 style={{ fontSize: 15 }}>Leave Types</h2>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4, marginBottom: 18 }}>
        Define whatever leave categories apply to your workspace — leave policy varies a lot by
        country, so there's no fixed set. Each type gets a flat annual allotment (reset every
        January 1st, no carryover) unless marked unlimited. An individual employee's number can be
        overridden on their Employee Detail page.
      </div>

      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Unlimited</th>
            <th>Days / Year</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {leaveTypes.map((lt) => (
            <LeaveTypeRow key={lt.id} leaveType={lt} />
          ))}
          <AddLeaveTypeRow />
        </tbody>
      </table>
    </div>
  )
}

function AttendanceSweepStatus({ organization }: { organization: Organization }) {
  const queryClient = useQueryClient()
  const now = useNow()
  const [error, setError] = useState<string | null>(null)

  const employeesQuery = useQuery({ queryKey: ['employees'], queryFn: listEmployees })
  const employeeById = new Map((employeesQuery.data ?? []).map((e) => [e.id, e]))

  const needsReviewQuery = useQuery({
    queryKey: ['attendance-needs-review'],
    queryFn: listNeedsReviewEntries,
  })
  const flaggedEntries = needsReviewQuery.data ?? []

  const mutation = useMutation({
    mutationFn: triggerSweepNow,
    onSuccess: (result) => {
      queryClient.setQueryData(['organization'], (old: Organization | undefined) =>
        old
          ? { ...old, last_swept_at: result.last_swept_at, last_swept_flagged_count: result.flagged_count }
          : old,
      )
      queryClient.invalidateQueries({ queryKey: ['attendance-needs-review'] })
    },
    onError: (err) => setError(getErrorMessage(err, 'Could not run the sweep — try again.')),
  })

  const flaggedCount = organization.last_swept_flagged_count ?? 0

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px' }}>
      <h2 style={{ fontSize: 15 }}>Attendance Sweep</h2>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4, marginBottom: 18 }}>
        Flags shifts left open too long (16+ hours) for manager review. Runs automatically every 6 hours.
      </div>

      {error && <div className="badge warn" style={{ marginBottom: 14 }}>{error}</div>}

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, marginBottom: 18 }}>
        <div style={{ fontSize: 14 }}>
          {organization.last_swept_at ? (
            <>
              Last ran {formatRelativeTime(organization.last_swept_at)}
              <span style={{ color: 'var(--text-secondary)' }}>
                {' '}
                · {flaggedCount} {flaggedCount === 1 ? 'entry' : 'entries'} flagged
              </span>
            </>
          ) : (
            <span style={{ color: 'var(--text-secondary)' }}>Hasn't run yet.</span>
          )}
        </div>
        <button
          type="button"
          className="ghost-btn"
          disabled={mutation.isPending}
          onClick={() => {
            setError(null)
            mutation.mutate()
          }}
        >
          {mutation.isPending ? 'Running…' : 'Run Sweep Now'}
        </button>
      </div>

      {flaggedEntries.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Employee</th>
              <th>Clocked In</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {flaggedEntries.map((entry) => {
              const employee = employeeById.get(entry.employee_id)
              return (
                <tr key={entry.id}>
                  <td style={{ fontWeight: 600 }}>
                    {employee ? `${employee.first_name} ${employee.last_name}` : entry.employee_id}
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>
                    {formatEntryDate(entry.clock_in)} at {formatTime(entry.clock_in)}
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>
                    {entry.clock_out
                      ? `Open ${formatDurationBetween(entry.clock_in, entry.clock_out)} before clocking out`
                      : `Still clocked in — open ${formatDurationBetween(entry.clock_in, now.toISOString())} and counting`}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {needsReviewQuery.isSuccess && flaggedEntries.length === 0 && (
        <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Nothing currently flagged.</div>
      )}
    </div>
  )
}

export default function Settings() {
  const { role } = useAuth()
  const orgQuery = useQuery({ queryKey: ['organization'], queryFn: getMyOrganization })

  if (role !== 'admin') {
    return <Navigate to="/dashboard" replace />
  }

  return (
    <>
      <PageHeader title="Settings" />
      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        {orgQuery.isLoading && <div style={{ color: 'var(--text-secondary)' }}>Loading…</div>}
        {orgQuery.isError && <div className="badge warn">Could not load organization settings.</div>}
        {orgQuery.data && (
          <>
            <OrganizationSettingsForm organization={orgQuery.data} />
            <LeaveTypesManager />
            <AttendanceSweepStatus organization={orgQuery.data} />

            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px' }}>
              <h2 style={{ fontSize: 15 }}>Dev Mailbox</h2>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4, marginBottom: 14 }}>
                No real email provider is wired up yet — view every simulated password reset,
                verification, and welcome email here instead of checking server logs.
              </div>
              <Link to="/dev-mailbox" className="ghost-btn" style={{ display: 'inline-block', textDecoration: 'none' }}>
                Open Dev Mailbox
              </Link>
            </div>
          </>
        )}
      </main>
    </>
  )
}
