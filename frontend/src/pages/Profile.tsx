import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { logoutEverywhere } from '../api/auth'
import { getMyEmployee } from '../api/employees'
import { listDepartments } from '../api/departments'
import { getMyLeaveBalance } from '../api/leaveRequests'
import { LeaveBalanceCards } from '../components/LeaveBalanceCards'
import { MfaSetupPanel } from '../components/MfaSetupPanel'
import { Modal } from '../components/Modal'
import { MyPersonalInfoPanel } from '../components/PersonalInfoPanel'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { formatDate } from '../lib/formatDate'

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

function SecurityCard() {
  const { logout } = useAuth()
  const [confirming, setConfirming] = useState(false)

  const mutation = useMutation({
    mutationFn: logoutEverywhere,
    onSuccess: () => {
      // The access token used for this very request is now revoked too —
      // follow up locally rather than waiting for the next request to 401.
      logout()
    },
  })

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24, display: 'flex', flexDirection: 'column', gap: 24 }}>
      <h2 style={{ fontSize: 15 }}>Security</h2>

      <div>
        <h3 style={{ fontSize: 13, fontWeight: 600, marginBottom: 10 }}>Two-factor authentication</h3>
        <MfaSetupPanel />
      </div>

      <div>
        <h3 style={{ fontSize: 13, fontWeight: 600, marginBottom: 10 }}>Sessions</h3>
        <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginBottom: 14 }}>
          If you think your account may have been accessed somewhere you don't recognize, you can sign out of every device at once, including this one.
        </p>
        <button type="button" className="ghost-btn" onClick={() => setConfirming(true)}>
          Log out of all devices
        </button>
      </div>

      {confirming && (
        <Modal title="Log out everywhere?" onClose={() => setConfirming(false)}>
          <p style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
            This immediately signs you out of every device, including this one. You'll need to log in again afterward.
          </p>
          {mutation.isError && (
            <div className="badge warn">Something went wrong. Please try again.</div>
          )}
          <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
            <button
              type="button"
              className="ghost-btn"
              onClick={() => setConfirming(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => mutation.mutate()}
              disabled={mutation.isPending}
            >
              {mutation.isPending ? 'Logging out…' : 'Log out everywhere'}
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}

export default function Profile() {
  const { role } = useAuth()

  const employeeQuery = useQuery({ queryKey: ['employee', 'me'], queryFn: getMyEmployee })
  const departmentsQuery = useQuery({ queryKey: ['departments'], queryFn: listDepartments })
  const balanceQuery = useQuery({ queryKey: ['leave-balance', 'me'], queryFn: getMyLeaveBalance })

  const employee = employeeQuery.data
  const departments = departmentsQuery.data ?? []
  const department = departments.find((d) => d.id === employee?.department_id)
  const balances = balanceQuery.data ?? []

  if (employeeQuery.isLoading || !employee) {
    const isUnlinked = isAxiosError(employeeQuery.error) && employeeQuery.error.response?.status === 403

    return (
      <>
        <PageHeader title="My Profile" />
        <main style={{ flexGrow: 1, padding: 32, color: 'var(--text-secondary)' }}>
          {employeeQuery.isError
            ? isUnlinked
              ? "Could not load your profile — your login may not be linked to an employee record yet. Ask an admin to link it."
              : 'Could not reach the server. Check your connection and try reloading the page.'
            : 'Loading…'}
        </main>
      </>
    )
  }

  return (
    <>
      <PageHeader title="My Profile" />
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
              {role ? ` · ${role[0].toUpperCase()}${role.slice(1)}` : ''}
            </div>
          </div>
        </div>

        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24 }}>
          <h2 style={{ fontSize: 15, marginBottom: 18 }}>Employee Information</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 20 }}>
            <Field label="Department" value={department?.name ?? '—'} />
            <Field label="Job Title" value={employee.job_title} />
            <Field label="Hire Date" value={formatDate(employee.hire_date)} />
          </div>
        </div>

        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24 }}>
          <h2 style={{ fontSize: 15, marginBottom: 18 }}>Leave Balance</h2>
          <LeaveBalanceCards balances={balances} isLoading={balanceQuery.isLoading} />
        </div>

        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: 24 }}>
          <h2 style={{ fontSize: 15, marginBottom: 18 }}>Personal Info</h2>
          <MyPersonalInfoPanel />
        </div>

        <SecurityCard />
      </main>
    </>
  )
}
