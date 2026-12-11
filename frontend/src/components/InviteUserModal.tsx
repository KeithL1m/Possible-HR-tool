import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { createUser, type AppUser, type UserRole } from '../api/users'
import { getErrorMessage } from '../lib/getErrorMessage'
import { Modal } from './Modal'

interface Props {
  employeeId: string
  defaultEmail?: string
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

export function InviteUserModal({ employeeId, defaultEmail, onClose, onCreated }: Props) {
  const [email, setEmail] = useState(defaultEmail ?? '')
  const [role, setRole] = useState<UserRole>('employee')
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<AppUser | null>(null)

  const mutation = useMutation({
    mutationFn: () => createUser({ email, role, employee_id: employeeId }),
    onSuccess: (data) => {
      setResult(data)
      onCreated()
    },
    onError: (err) => setError(getErrorMessage(err, 'Could not create the login — check the email and try again.')),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  if (result) {
    return (
      <Modal title="Login Created" onClose={onClose}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="badge success" style={{ width: '100%', boxSizing: 'border-box' }}>
            An email with login instructions and a temporary password was sent to {result.email}.
          </div>
          <button type="button" className="btn-primary" style={{ justifyContent: 'center' }} onClick={onClose}>
            Done
          </button>
        </div>
      </Modal>
    )
  }

  return (
    <Modal title="Invite to Log In" onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && <div className="badge warn">{error}</div>}
        <label style={labelStyle}>
          Email
          <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Role
          <select value={role} onChange={(e) => setRole(e.target.value as UserRole)} style={inputStyle}>
            <option value="employee">Employee</option>
            <option value="manager">Manager</option>
            <option value="admin">Admin</option>
          </select>
        </label>
        <button type="submit" className="btn-primary" disabled={mutation.isPending} style={{ justifyContent: 'center', marginTop: 8 }}>
          {mutation.isPending ? 'Creating…' : 'Create Login'}
        </button>
      </form>
    </Modal>
  )
}
