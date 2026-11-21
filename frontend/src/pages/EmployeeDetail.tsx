import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { listAuditLogs } from '../api/auditLogs'
import { listDepartments } from '../api/departments'
import { getEmployee } from '../api/employees'
import { adminDisableMfa, listUsers, updateUser } from '../api/users'
import { EditEmployeeModal } from '../components/EditEmployeeModal'
import { InviteUserModal } from '../components/InviteUserModal'
import { LeaveOverridesPanel } from '../components/LeaveOverridesPanel'
import { PageHeader } from '../components/PageHeader'
import { PersonalInfoPanel } from '../components/PersonalInfoPanel'
import { useAuth } from '../context/useAuth'
import { formatActionLabel, formatRelativeTime } from '../lib/formatActivity'
import { formatDate } from '../lib/formatDate'

type Tab = 'overview' | 'personal' | 'leave'

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div style={{ fontSize: 12, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.03em', marginBottom: 4 }}>
        {label}
      </div>
      <div style={{ fontSize: 14, fontWeight: 500 }}>{value}</div>
    </div>
  )
}

export default function EmployeeDetail() {
  const { employeeId } = useParams<{ employeeId: string }>()
  const { role } = useAuth()
  const canManage = role === 'admin' || role === 'manager'
  const isAdmin = role === 'admin' // creating logins is admin_only on the backend, stricter than canManage
  const queryClient = useQueryClient()
  const [showEditModal, setShowEditModal] = useState(false)
  const [showInviteModal, setShowInviteModal] = useState(false)
  const [tab, setTab] = useState<Tab>('overview')

  const employeeQuery = useQuery({
    queryKey: ['employee', employeeId],
    queryFn: () => getEmployee(employeeId as string),
    enabled: Boolean(employeeId),
  })
  const departmentsQuery = useQuery({ queryKey: ['departments'], queryFn: listDepartments })
  const activityQuery = useQuery({
    queryKey: ['audit-logs', { entityType: 'employee', entityId: employeeId }],
    queryFn: () => listAuditLogs({ entityType: 'employee', entityId: employeeId }),
    enabled: Boolean(employeeId),
  })

  const employee = employeeQuery.data
  const departments = departmentsQuery.data ?? []
  const department = departments.find((d) => d.id === employee?.department_id)

  const managerQuery = useQuery({
    queryKey: ['employee', department?.manager_employee_id],
    queryFn: () => getEmployee(department!.manager_employee_id as string),
    enabled: Boolean(department?.manager_employee_id),
  })

  const usersQuery = useQuery({
    queryKey: ['users'],
    queryFn: listUsers,
    enabled: isAdmin && Boolean(employee?.user_id),
  })
  const linkedUser = usersQuery.data?.find((u) => u.id === employee?.user_id)

  const toggleActiveMutation = useMutation({
    mutationFn: () => updateUser(linkedUser!.id, { is_active: !linkedUser!.is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  const disableMfaMutation = useMutation({
    mutationFn: () => adminDisableMfa(linkedUser!.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  if (employeeQuery.isLoading || !employee) {
    return (
      <>
        <PageHeader title="Employee Detail" />
        <main style={{ flexGrow: 1, padding: 32, color: 'var(--text-secondary)' }}>
          {employeeQuery.isError ? 'Could not load this employee.' : 'Loading…'}
        </main>
      </>
    )
  }

  return (
    <>
      <header
        style={{
          height: 72,
          flexShrink: 0,
          borderBottom: '1px solid var(--border)',
          display: 'flex',
          alignItems: 'center',
          padding: '0 32px',
          background: 'var(--surface)',
          boxSizing: 'border-box',
        }}
      >
        <Link to="/employees" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13, color: 'var(--text-secondary)', fontWeight: 600 }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M19 12H5" />
            <path d="M12 19l-7-7 7-7" />
          </svg>
          Back to Employees
        </Link>
      </header>

      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24, display: 'flex', alignItems: 'center', gap: 20 }}>
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: '50%',
              background: 'var(--accent-soft)',
              color: 'var(--accent-dark)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontFamily: 'var(--font-heading)',
              fontWeight: 700,
              fontSize: 22,
              flexShrink: 0,
            }}
          >
            {employee.first_name[0]}
            {employee.last_name[0]}
          </div>
          <div style={{ flexGrow: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <h1 style={{ fontSize: 22 }}>
                {employee.first_name} {employee.last_name}
              </h1>
              <span className={`badge ${employee.status === 'active' ? 'success' : 'neutral'}`}>
                {employee.status === 'active' ? 'Active' : 'Terminated'}
              </span>
            </div>
            <div style={{ color: 'var(--text-secondary)', fontSize: 14, marginTop: 2 }}>
              {employee.job_title}
              {department ? ` · ${department.name}` : ''}
            </div>
          </div>
          {canManage && (
            <button
              type="button"
              onClick={() => setShowEditModal(true)}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '9px 16px', border: '1px solid var(--border)', borderRadius: 8, background: 'var(--surface)', fontSize: 14, fontWeight: 600, cursor: 'pointer' }}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 20h9" />
                <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
              </svg>
              Edit
            </button>
          )}
        </div>

        <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid var(--border)' }}>
          <button
            type="button"
            onClick={() => setTab('overview')}
            style={{
              background: 'none',
              border: 'none',
              borderBottom: tab === 'overview' ? '2px solid var(--accent)' : '2px solid transparent',
              color: tab === 'overview' ? 'var(--accent-dark)' : 'var(--text-secondary)',
              fontWeight: 600,
              fontSize: 14,
              padding: '10px 4px',
              marginBottom: -1,
              cursor: 'pointer',
            }}
          >
            Overview
          </button>
          {canManage && (
            <button
              type="button"
              onClick={() => setTab('personal')}
              style={{
                background: 'none',
                border: 'none',
                borderBottom: tab === 'personal' ? '2px solid var(--accent)' : '2px solid transparent',
                color: tab === 'personal' ? 'var(--accent-dark)' : 'var(--text-secondary)',
                fontWeight: 600,
                fontSize: 14,
                padding: '10px 4px',
                marginLeft: 20,
                marginBottom: -1,
                cursor: 'pointer',
              }}
            >
              Personal Info
            </button>
          )}
          {canManage && (
            <button
              type="button"
              onClick={() => setTab('leave')}
              style={{
                background: 'none',
                border: 'none',
                borderBottom: tab === 'leave' ? '2px solid var(--accent)' : '2px solid transparent',
                color: tab === 'leave' ? 'var(--accent-dark)' : 'var(--text-secondary)',
                fontWeight: 600,
                fontSize: 14,
                padding: '10px 4px',
                marginLeft: 20,
                marginBottom: -1,
                cursor: 'pointer',
              }}
            >
              Leave
            </button>
          )}
        </div>

        {tab === 'overview' && (
          <>
            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 15, marginBottom: 18 }}>Employee Information</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 20 }}>
                <Field label="Department" value={department?.name ?? '—'} />
                <Field label="Hire Date" value={formatDate(employee.hire_date)} />
                <Field label="Manager" value={managerQuery.data ? `${managerQuery.data.first_name} ${managerQuery.data.last_name}` : '—'} />
                <div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.03em', marginBottom: 4 }}>
                    Login Account
                  </div>
                  {employee.user_id ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className={`badge ${linkedUser?.is_active === false ? 'neutral' : 'success'}`}>
                        {linkedUser?.is_active === false ? 'Deactivated' : 'Active'}
                      </span>
                      {isAdmin && linkedUser && (
                        <button
                          type="button"
                          className="ghost-btn"
                          style={{ padding: '2px 10px', fontSize: 12 }}
                          disabled={toggleActiveMutation.isPending}
                          onClick={() => toggleActiveMutation.mutate()}
                        >
                          {linkedUser.is_active ? 'Deactivate' : 'Reactivate'}
                        </button>
                      )}
                    </div>
                  ) : isAdmin ? (
                    <button
                      type="button"
                      className="ghost-btn"
                      style={{ padding: '4px 10px', fontSize: 13 }}
                      onClick={() => setShowInviteModal(true)}
                    >
                      Invite to Log In
                    </button>
                  ) : (
                    <div style={{ fontSize: 14, fontWeight: 500, color: 'var(--text-secondary)' }}>Not linked</div>
                  )}
                </div>
                {employee.user_id && linkedUser && (
                  <div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.03em', marginBottom: 4 }}>
                      Two-Factor Auth
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className={`badge ${linkedUser.mfa_enabled ? 'success' : 'neutral'}`}>
                        {linkedUser.mfa_enabled ? 'Enabled' : 'Not enabled'}
                      </span>
                      {isAdmin && linkedUser.mfa_enabled && (
                        <button
                          type="button"
                          className="ghost-btn"
                          style={{ padding: '2px 10px', fontSize: 12 }}
                          disabled={disableMfaMutation.isPending}
                          onClick={() => disableMfaMutation.mutate()}
                          title="For when they've lost both their device and their recovery codes"
                        >
                          Disable
                        </button>
                      )}
                    </div>
                  </div>
                )}
                <Field label="Status" value={employee.status === 'active' ? 'Active' : 'Terminated'} />
              </div>
            </div>

            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24, flexGrow: 1, display: 'flex', flexDirection: 'column' }}>
              <h2 style={{ fontSize: 15, marginBottom: 4 }}>Activity</h2>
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
          </>
        )}

        {tab === 'personal' && canManage && (
          <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24, flexGrow: 1 }}>
            <PersonalInfoPanel employeeId={employee.id} />
          </div>
        )}

        {tab === 'leave' && canManage && (
          <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24, flexGrow: 1 }}>
            <LeaveOverridesPanel employeeId={employee.id} />
          </div>
        )}
      </main>

      {showEditModal && (
        <EditEmployeeModal
          employee={employee}
          departments={departments}
          onClose={() => setShowEditModal(false)}
          onUpdated={() => {
            queryClient.invalidateQueries({ queryKey: ['employee', employeeId] })
            queryClient.invalidateQueries({ queryKey: ['employees'] })
            setShowEditModal(false)
          }}
        />
      )}

      {showInviteModal && (
        <InviteUserModal
          employeeId={employee.id}
          onClose={() => setShowInviteModal(false)}
          onCreated={() => {
            queryClient.invalidateQueries({ queryKey: ['employee', employeeId] })
          }}
        />
      )}
    </>
  )
}
