import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { createLeaveRequest } from '../api/leaveRequests'
import { listLeaveTypes } from '../api/leaveTypes'
import { getErrorMessage } from '../lib/getErrorMessage'
import { Modal } from './Modal'

interface Props {
  onClose: () => void
  onCreated: () => void
}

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

export function RequestLeaveModal({ onClose, onCreated }: Props) {
  const leaveTypesQuery = useQuery({ queryKey: ['leave-types'], queryFn: listLeaveTypes })
  const leaveTypes = leaveTypesQuery.data ?? []
  const [leaveTypeId, setLeaveTypeId] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)

  const effectiveLeaveTypeId = leaveTypeId || leaveTypes[0]?.id || ''

  const mutation = useMutation({
    mutationFn: () =>
      createLeaveRequest({
        leave_type_id: effectiveLeaveTypeId,
        start_date: startDate,
        end_date: endDate,
        reason,
      }),
    onSuccess: onCreated,
    onError: (err) =>
      setError(getErrorMessage(err, 'Could not submit the request — check the dates and try again.')),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <Modal title="Request Leave" onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && <div className="badge warn">{error}</div>}
        <label style={labelStyle}>
          Type
          <select
            required
            value={effectiveLeaveTypeId}
            onChange={(e) => setLeaveTypeId(e.target.value)}
            style={inputStyle}
          >
            {leaveTypes.map((lt) => (
              <option key={lt.id} value={lt.id}>
                {lt.name}
              </option>
            ))}
          </select>
        </label>
        <label style={labelStyle}>
          Start Date
          <input required type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          End Date
          <input required type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Reason
          <input required value={reason} onChange={(e) => setReason(e.target.value)} style={inputStyle} />
        </label>
        <button
          type="submit"
          className="btn-primary"
          disabled={mutation.isPending || !effectiveLeaveTypeId}
          style={{ justifyContent: 'center', marginTop: 8 }}
        >
          {mutation.isPending ? 'Submitting…' : 'Submit Request'}
        </button>
      </form>
    </Modal>
  )
}
