import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { listEmployees } from '../api/employees'
import {
  approveLeaveRequest,
  getMyLeaveBalance,
  listLeaveRequests,
  listMyLeaveRequests,
  rejectLeaveRequest,
} from '../api/leaveRequests'
import { listLeaveTypes } from '../api/leaveTypes'
import { PageHeader } from '../components/PageHeader'
import { RequestLeaveModal } from '../components/RequestLeaveModal'
import { useAuth } from '../context/useAuth'
import { formatDate } from '../lib/formatDate'

function titleCase(value: string): string {
  return value[0].toUpperCase() + value.slice(1)
}

export default function Leave() {
  const { role } = useAuth()
  const canManage = role === 'admin' || role === 'manager'
  const queryClient = useQueryClient()
  const [showRequestModal, setShowRequestModal] = useState(false)

  const myRequestsQuery = useQuery({ queryKey: ['leave-requests', 'me'], queryFn: listMyLeaveRequests })
  const balanceQuery = useQuery({ queryKey: ['leave-balance', 'me'], queryFn: getMyLeaveBalance })
  const leaveTypesQuery = useQuery({ queryKey: ['leave-types'], queryFn: listLeaveTypes })
  const teamRequestsQuery = useQuery({
    queryKey: ['leave-requests', 'org'],
    queryFn: () => listLeaveRequests(),
    enabled: canManage,
  })
  const employeesQuery = useQuery({ queryKey: ['employees'], queryFn: listEmployees, enabled: canManage })

  const myRequests = myRequestsQuery.data ?? []
  const teamRequests = teamRequestsQuery.data ?? []
  const employeeById = new Map((employeesQuery.data ?? []).map((e) => [e.id, e]))
  const leaveTypeById = new Map((leaveTypesQuery.data ?? []).map((lt) => [lt.id, lt]))
  const leaveTypeName = (id: string) => leaveTypeById.get(id)?.name ?? id

  const pendingCount = myRequests.filter((r) => r.status === 'pending').length
  const approvedCount = myRequests.filter((r) => r.status === 'approved').length
  const rejectedCount = myRequests.filter((r) => r.status === 'rejected').length

  const decisionMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: 'approve' | 'reject' }) =>
      decision === 'approve' ? approveLeaveRequest(id) : rejectLeaveRequest(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['leave-requests'] })
      queryClient.invalidateQueries({ queryKey: ['leave-balance'] })
    },
  })

  const balances = balanceQuery.data ?? []
  // Unlimited types (allocated === null) have nothing numeric to show, so
  // they're left out of the balance cards entirely — they're still fully
  // selectable as a request type below, just not shown as a "balance."
  const limitedBalances = balances.filter(
    (b): b is typeof b & { allocated: number; available: number } => b.allocated !== null,
  )

  return (
    <>
      <PageHeader title="Leave">
        <button type="button" className="btn-primary" onClick={() => setShowRequestModal(true)}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Request Leave
        </button>
      </PageHeader>

      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        <div style={{ display: 'flex', gap: 20 }}>
          <div style={{ flex: 1, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Pending</div>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700, color: 'var(--warn-text)' }}>{pendingCount}</div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Awaiting a decision</div>
          </div>
          <div style={{ flex: 1, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Approved</div>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700 }}>{approvedCount}</div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>All time</div>
          </div>
          <div style={{ flex: 1, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Rejected</div>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700 }}>{rejectedCount}</div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>All time</div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap' }}>
          {limitedBalances.map((balance) => (
            <div
              key={balance.leave_type_id}
              style={{ flex: '1 1 200px', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 8 }}
            >
              <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
                {balance.leave_type_name} Days Left
              </div>
              <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700 }}>
                {balance.available}
              </div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                of {balance.allocated} this year
              </div>
            </div>
          ))}
          {balances.length === 0 && !balanceQuery.isLoading && (
            <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
              No leave types configured yet — ask an admin to add some on Settings.
            </div>
          )}
          {balances.length > 0 && limitedBalances.length === 0 && !balanceQuery.isLoading && (
            <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
              All configured leave types are unlimited — nothing to track here.
            </div>
          )}
        </div>

        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden' }}>
          <div style={{ padding: '16px 16px 0' }}>
            <h2 style={{ fontSize: 15, padding: '0 4px 12px' }}>My Requests</h2>
          </div>
          <table>
            <thead>
              <tr>
                <th>Type</th>
                <th>Start Date</th>
                <th>End Date</th>
                <th>Reason</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {myRequests.map((req) => (
                <tr key={req.id}>
                  <td style={{ fontWeight: 600 }}>{leaveTypeName(req.leave_type_id)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{formatDate(req.start_date)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{formatDate(req.end_date)}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{req.reason}</td>
                  <td>
                    <span className={`badge ${req.status === 'pending' ? 'warn' : req.status === 'approved' ? 'success' : 'neutral'}`}>
                      {titleCase(req.status)}
                    </span>
                  </td>
                </tr>
              ))}
              {myRequests.length === 0 && !myRequestsQuery.isLoading && (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                    No leave requests yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {canManage && (
          <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden', flexGrow: 1 }}>
            <div style={{ padding: '16px 16px 0' }}>
              <h2 style={{ fontSize: 15, padding: '0 4px 12px' }}>Team Requests</h2>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Type</th>
                  <th>Dates</th>
                  <th>Reason</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {teamRequests.map((req) => {
                  const employee = employeeById.get(req.employee_id)
                  return (
                    <tr key={req.id}>
                      <td style={{ fontWeight: 600 }}>{employee ? `${employee.first_name} ${employee.last_name}` : req.employee_id}</td>
                      <td style={{ color: 'var(--text-secondary)' }}>{leaveTypeName(req.leave_type_id)}</td>
                      <td style={{ color: 'var(--text-secondary)' }}>
                        {formatDate(req.start_date)} – {formatDate(req.end_date)}
                      </td>
                      <td style={{ color: 'var(--text-secondary)' }}>{req.reason}</td>
                      <td>
                        <span className={`badge ${req.status === 'pending' ? 'warn' : req.status === 'approved' ? 'success' : 'neutral'}`}>
                          {titleCase(req.status)}
                        </span>
                      </td>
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
                    </tr>
                  )
                })}
                {teamRequests.length === 0 && !teamRequestsQuery.isLoading && (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                      No team requests yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </main>

      {showRequestModal && (
        <RequestLeaveModal
          onClose={() => setShowRequestModal(false)}
          onCreated={() => {
            queryClient.invalidateQueries({ queryKey: ['leave-requests'] })
            queryClient.invalidateQueries({ queryKey: ['leave-balance'] })
            setShowRequestModal(false)
          }}
        />
      )}
    </>
  )
}
