import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getEmployeePersonalInfo,
  getMyPersonalInfo,
  updateEmployeePersonalInfo,
  updateMyPersonalInfo,
  type EmployeePersonalInfo,
  type EmployeePersonalInfoInput,
} from '../api/employeePersonalInfo'
import { useStepUpAuth } from '../hooks/useStepUpAuth'
import { formatDate } from '../lib/formatDate'

interface Props {
  employeeId: string
}

interface ViewProps {
  queryKey: unknown[]
  queryFn: () => Promise<EmployeePersonalInfo>
  mutationFn: (input: EmployeePersonalInfoInput) => Promise<EmployeePersonalInfo>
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

function PasswordGate({ onUnlocked }: { onUnlocked: () => void }) {
  const { verify } = useStepUpAuth()
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await verify(password)
      onUnlocked()
    } catch {
      setError('Incorrect password')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16, padding: '40px 24px', textAlign: 'center' }}>
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--text-secondary)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
        <rect x="3" y="11" width="18" height="10" rx="2" />
        <path d="M7 11V7a5 5 0 0 1 10 0v4" />
      </svg>
      <div>
        <div style={{ fontWeight: 600, fontSize: 15 }}>Confirm it's you</div>
        <div style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 2 }}>
          Re-enter your password to view this employee's personal information.
        </div>
      </div>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10, width: 280 }}>
        {error && <div className="badge warn">{error}</div>}
        <input
          type="password"
          placeholder="Your password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          style={inputStyle}
        />
        <button type="submit" className="btn-primary" disabled={submitting} style={{ justifyContent: 'center' }}>
          {submitting ? 'Verifying…' : 'Unlock'}
        </button>
      </form>
    </div>
  )
}

function PersonalInfoView({ queryKey, queryFn, mutationFn }: ViewProps) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const infoQuery = useQuery({ queryKey, queryFn })

  const [form, setForm] = useState<EmployeePersonalInfo | null>(null)

  function startEditing() {
    setForm(infoQuery.data ?? null)
    setEditing(true)
  }

  const mutation = useMutation({
    mutationFn,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey })
      setEditing(false)
    },
  })

  if (infoQuery.isLoading) {
    return <div style={{ padding: '12px 0', color: 'var(--text-secondary)' }}>Loading…</div>
  }
  if (!infoQuery.data) {
    return <div style={{ padding: '12px 0', color: 'var(--text-secondary)' }}>Could not load personal info.</div>
  }

  if (editing && form) {
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault()
          mutation.mutate(form)
        }}
        style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
      >
        <label style={labelStyle}>
          Personal Email
          <input
            type="email"
            value={form.personal_email ?? ''}
            onChange={(e) => setForm({ ...form, personal_email: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Phone Number
          <input
            value={form.phone_number ?? ''}
            onChange={(e) => setForm({ ...form, phone_number: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Address
          <input
            value={form.address ?? ''}
            onChange={(e) => setForm({ ...form, address: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Date of Birth
          <input
            type="date"
            value={form.date_of_birth ?? ''}
            onChange={(e) => setForm({ ...form, date_of_birth: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Emergency Contact Name
          <input
            value={form.emergency_contact_name ?? ''}
            onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <label style={labelStyle}>
          Emergency Contact Phone
          <input
            value={form.emergency_contact_phone ?? ''}
            onChange={(e) => setForm({ ...form, emergency_contact_phone: e.target.value || null })}
            style={inputStyle}
          />
        </label>
        <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
          <button type="submit" className="btn-primary" disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Save'}
          </button>
          <button type="button" className="ghost-btn" onClick={() => setEditing(false)}>
            Cancel
          </button>
        </div>
      </form>
    )
  }

  const info = infoQuery.data
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 20 }}>
        <Field label="Personal Email" value={info.personal_email ?? '—'} />
        <Field label="Phone Number" value={info.phone_number ?? '—'} />
        <Field label="Address" value={info.address ?? '—'} />
        <Field label="Date of Birth" value={info.date_of_birth ? formatDate(info.date_of_birth) : '—'} />
        <Field label="Emergency Contact" value={info.emergency_contact_name ?? '—'} />
        <Field label="Emergency Contact Phone" value={info.emergency_contact_phone ?? '—'} />
      </div>
      <div>
        <button type="button" className="ghost-btn" onClick={startEditing}>
          Edit Personal Info
        </button>
      </div>
    </div>
  )
}

export function PersonalInfoPanel({ employeeId }: Props) {
  const { isUnlocked } = useStepUpAuth()
  const [, forceRerender] = useState(0)

  if (!isUnlocked) {
    return <PasswordGate onUnlocked={() => forceRerender((n) => n + 1)} />
  }

  return (
    <PersonalInfoView
      queryKey={['employee-personal-info', employeeId]}
      queryFn={() => getEmployeePersonalInfo(employeeId)}
      mutationFn={(input) => updateEmployeePersonalInfo(employeeId, input)}
    />
  )
}

// Self-service: an employee viewing/editing their own record. No password
// re-check here — unlike the admin panel above, this isn't someone looking at
// someone else's sensitive data, just a normal part of their own session.
export function MyPersonalInfoPanel() {
  return (
    <PersonalInfoView
      queryKey={['employee-personal-info', 'me']}
      queryFn={getMyPersonalInfo}
      mutationFn={updateMyPersonalInfo}
    />
  )
}
