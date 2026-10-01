import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { createOvertimeRequest } from '../api/overtimeRequests'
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

export function RequestOvertimeModal({ onClose, onCreated }: Props) {
  const [date, setDate] = useState('')
  const [expectedHours, setExpectedHours] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () => createOvertimeRequest({ date, expected_hours: Number(expectedHours), reason }),
    onSuccess: onCreated,
    onError: (err) => setError(getErrorMessage(err, 'Could not submit the request — try again.')),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <Modal title="Request Overtime" onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && <div className="badge warn">{error}</div>}
        <label style={labelStyle}>
          Date
          <input required type="date" value={date} onChange={(e) => setDate(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Expected Hours
          <input
            required
            type="number"
            step="0.5"
            min="0.5"
            value={expectedHours}
            onChange={(e) => setExpectedHours(e.target.value)}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Reason
          <input required value={reason} onChange={(e) => setReason(e.target.value)} style={inputStyle} />
        </label>
        <button type="submit" className="btn-primary" disabled={mutation.isPending} style={{ justifyContent: 'center', marginTop: 8 }}>
          {mutation.isPending ? 'Submitting…' : 'Submit Request'}
        </button>
      </form>
    </Modal>
  )
}
