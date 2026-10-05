import { useQuery } from '@tanstack/react-query'
import { listActiveEntries } from '../api/attendance'
import { listAuditLogs } from '../api/auditLogs'
import { listDepartments } from '../api/departments'
import { listEmployees } from '../api/employees'
import { listLeaveRequests } from '../api/leaveRequests'
import { listOvertimeRequests } from '../api/overtimeRequests'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { formatActionLabel, formatRelativeTime } from '../lib/formatActivity'
import { formatDurationBetween, formatTime } from '../lib/formatTime'
import { useNow } from '../hooks/useNow'

function StatCard({ label, value, note, muted = false }: { label: string; value: string; note: string; muted?: boolean }) {
  return (
    <div
      style={{
        flex: 1,
        background: 'var(--surface)',
        border: '1px solid var(--border)',
        borderRadius: 12,
        padding: '20px 22px',
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
      }}
    >
      <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
        {label}
      </div>
      <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700, color: muted ? 'var(--text-secondary)' : undefined }}>
        {value}
      </div>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>{note}</div>
    </div>
  )
}

export default function Dashboard() {
  const { role } = useAuth()
  const canManage = role === 'admin' || role === 'manager'
  const now = useNow()
  const employeesQuery = useQuery({ queryKey: ['employees'], queryFn: listEmployees })
  const departmentsQuery = useQuery({ queryKey: ['departments'], queryFn: listDepartments })
  const activityQuery = useQuery({
    queryKey: ['audit-logs', { limit: 5 }],
    queryFn: () => listAuditLogs({ limit: 5 }),
  })
  // Pending approvals and the active-now list are manager/admin views on the
  // backend (403 for an employee), so these only run when canManage.
  const pendingLeaveQuery = useQuery({
    queryKey: ['leave-requests', 'pending'],
    queryFn: () => listLeaveRequests('pending'),
    enabled: canManage,
  })
  const pendingOvertimeQuery = useQuery({
    queryKey: ['overtime-requests', 'pending'],
    queryFn: () => listOvertimeRequests('pending'),
    enabled: canManage,
  })
  const activeEntriesQuery = useQuery({
    queryKey: ['attendance-active'],
    queryFn: listActiveEntries,
    enabled: canManage,
    refetchInterval: 60_000,
  })

  const employees = employeesQuery.data ?? []
  const departments = departmentsQuery.data ?? []
  const pendingApprovals = (pendingLeaveQuery.data?.length ?? 0) + (pendingOvertimeQuery.data?.length ?? 0)
  const activeEntries = activeEntriesQuery.data ?? []
  const employeeById = new Map(employees.map((e) => [e.id, e]))

  const departmentCounts = departments
    .map((dept) => ({
      name: dept.name,
      count: employees.filter((emp) => emp.department_id === dept.id).length,
    }))
    .sort((a, b) => b.count - a.count)
  const maxDeptCount = Math.max(1, ...departmentCounts.map((d) => d.count))

  return (
    <>
      <PageHeader title="Dashboard" />
      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 24, boxSizing: 'border-box' }}>
        <div style={{ display: 'flex', gap: 20 }}>
          <StatCard
            label="Total Employees"
            value={employeesQuery.isLoading ? '…' : String(employees.length)}
            note="Across the org"
          />
          <StatCard
            label="Departments"
            value={departmentsQuery.isLoading ? '…' : String(departments.length)}
            note="Across the org"
          />
          <StatCard
            label="Active Today"
            value={canManage ? (activeEntriesQuery.isLoading ? '…' : String(activeEntries.length)) : '—'}
            note={canManage ? 'Currently clocked in' : 'Visible to managers and admins'}
            muted={!canManage}
          />
          <StatCard
            label="Pending Approvals"
            value={pendingLeaveQuery.isLoading || pendingOvertimeQuery.isLoading ? '…' : String(pendingApprovals)}
            note="Leave + overtime requests"
          />
        </div>

        {canManage && (
          <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 24px' }}>
            <h2 style={{ fontSize: 15, marginBottom: 14 }}>Who's Working Now</h2>
            {activeEntriesQuery.isLoading && (
              <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>
            )}
            {!activeEntriesQuery.isLoading && activeEntries.length === 0 && (
              <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>No one is currently clocked in.</div>
            )}
            {activeEntries.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
                {activeEntries.map((entry) => {
                  const employee = employeeById.get(entry.employee_id)
                  return (
                    <div
                      key={entry.id}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10,
                        border: '1px solid var(--border)',
                        borderRadius: 10,
                        padding: '8px 14px',
                      }}
                    >
                      <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--success-text)', flexShrink: 0 }} />
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600 }}>
                          {employee ? `${employee.first_name} ${employee.last_name}` : entry.employee_id}
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                          Since {formatTime(entry.clock_in)} · {formatDurationBetween(entry.clock_in, now.toISOString())}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}

        <div
          style={{
            border: '1px dashed var(--border)',
            borderRadius: 12,
            padding: '16px 20px',
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            color: 'var(--text-secondary)',
            fontSize: 13,
          }}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}>
            <path d="M12 3l1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3z" />
          </svg>
          <span>
            <strong style={{ color: 'var(--text-primary)' }}>AI-powered scheduling &amp; anomaly detection</strong> lands
            in Phase 2 — this dashboard will surface flagged attendance patterns here.
          </span>
        </div>

        <div style={{ display: 'flex', gap: 20, flexGrow: 1, minHeight: 0 }}>
          <div style={{ flex: 1.4, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 24px', display: 'flex', flexDirection: 'column' }}>
            <h2 style={{ fontSize: 15, marginBottom: 4 }}>Recent Activity</h2>
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              {activityQuery.isLoading && (
                <div style={{ padding: '12px 0', color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>
              )}
              {activityQuery.data?.length === 0 && (
                <div style={{ padding: '12px 0', color: 'var(--text-secondary)', fontSize: 14 }}>No activity yet.</div>
              )}
              {activityQuery.data?.map((entry, i) => (
                <div
                  key={entry.id}
                  style={{
                    display: 'flex',
                    gap: 12,
                    padding: '12px 0',
                    borderBottom: i < activityQuery.data.length - 1 ? '1px solid var(--border)' : 'none',
                  }}
                >
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)', marginTop: 7, flexShrink: 0 }} />
                  <div>
                    <div style={{ fontSize: 14 }}>{formatActionLabel(entry.action)}</div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      {entry.actor_email ?? 'System'} · {formatRelativeTime(entry.created_at)}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ flex: 1, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 24px', display: 'flex', flexDirection: 'column' }}>
            <h2 style={{ fontSize: 15, marginBottom: 14 }}>Departments</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {departmentCounts.length === 0 && !departmentsQuery.isLoading && (
                <div style={{ color: 'var(--text-secondary)', fontSize: 13 }}>No departments yet.</div>
              )}
              {departmentCounts.map((dept) => (
                <div key={dept.name}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                    <span>{dept.name}</span>
                    <span style={{ color: 'var(--text-secondary)' }}>{dept.count}</span>
                  </div>
                  <div style={{ height: 6, background: 'var(--neutral-bg)', borderRadius: 999 }}>
                    <div
                      style={{
                        height: '100%',
                        width: `${(dept.count / maxDeptCount) * 100}%`,
                        background: 'var(--accent)',
                        borderRadius: 999,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </main>
    </>
  )
}
