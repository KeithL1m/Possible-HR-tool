import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  clearEmployeeLeaveOverride,
  listEmployeeLeaveOverrides,
  setEmployeeLeaveOverride,
} from '../api/leaveTypes'
import { getErrorMessage } from '../lib/getErrorMessage'

interface Props {
  employeeId: string
}

function OverrideRow({ employeeId, leaveTypeId, leaveTypeName, daysPerYear, isOverride }: {
  employeeId: string
  leaveTypeId: string
  leaveTypeName: string
  daysPerYear: number | null
  isOverride: boolean
}) {
  const queryClient = useQueryClient()
  const [value, setValue] = useState(daysPerYear === null ? '' : String(daysPerYear))
  const [error, setError] = useState<string | null>(null)

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ['leave-overrides', employeeId] })

  const setMutation = useMutation({
    mutationFn: () => setEmployeeLeaveOverride(employeeId, leaveTypeId, Number(value)),
    onSuccess: invalidate,
    onError: (err) => setError(getErrorMessage(err, 'Could not save this override.')),
  })

  const clearMutation = useMutation({
    mutationFn: () => clearEmployeeLeaveOverride(employeeId, leaveTypeId),
    onSuccess: invalidate,
    onError: (err) => setError(getErrorMessage(err, 'Could not reset this override.')),
  })

  return (
    <tr>
      <td style={{ fontWeight: 600 }}>{leaveTypeName}</td>
      <td>
        <input
          type="number"
          min={0}
          max={365}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          style={{ width: 90, padding: '6px 10px', border: '1px solid var(--border)', borderRadius: 8, fontSize: 14, fontFamily: 'inherit' }}
        />
      </td>
      <td>
        {isOverride ? (
          <span className="badge warn">Custom</span>
        ) : (
          <span className="badge neutral">Org default</span>
        )}
      </td>
      <td style={{ textAlign: 'right' }}>
        <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end' }}>
          <button
            type="button"
            className="ghost-btn"
            style={{ padding: '4px 10px', fontSize: 12 }}
            disabled={setMutation.isPending || !value}
            onClick={() => {
              setError(null)
              setMutation.mutate()
            }}
          >
            Save
          </button>
          {isOverride && (
            <button
              type="button"
              className="ghost-btn"
              style={{ padding: '4px 10px', fontSize: 12 }}
              disabled={clearMutation.isPending}
              onClick={() => {
                setError(null)
                clearMutation.mutate()
              }}
            >
              Reset to default
            </button>
          )}
        </div>
        {error && <div style={{ fontSize: 11, color: 'var(--warn-text)', marginTop: 4 }}>{error}</div>}
      </td>
    </tr>
  )
}

export function LeaveOverridesPanel({ employeeId }: Props) {
  const overridesQuery = useQuery({
    queryKey: ['leave-overrides', employeeId],
    queryFn: () => listEmployeeLeaveOverrides(employeeId),
  })
  const overrides = overridesQuery.data ?? []

  return (
    <div>
      <h2 style={{ fontSize: 15, marginBottom: 4 }}>Leave Allotments</h2>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginBottom: 18 }}>
        Overrides this employee's annual days for a specific leave type, instead of the
        organization's default (set on Settings). Types with no annual limit aren't shown here.
      </div>

      {overridesQuery.isLoading && <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>}

      {overrides.filter((o) => o.days_per_year !== null || o.is_override).length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Leave Type</th>
              <th>Days / Year</th>
              <th>Source</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {overrides
              .filter((o) => o.days_per_year !== null || o.is_override)
              .map((o) => (
                <OverrideRow
                  key={o.leave_type_id}
                  employeeId={employeeId}
                  leaveTypeId={o.leave_type_id}
                  leaveTypeName={o.leave_type_name}
                  daysPerYear={o.days_per_year}
                  isOverride={o.is_override}
                />
              ))}
          </tbody>
        </table>
      )}

      {!overridesQuery.isLoading && overrides.every((o) => o.days_per_year === null && !o.is_override) && (
        <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
          No leave types with an annual limit are configured for this organization.
        </div>
      )}
    </div>
  )
}
