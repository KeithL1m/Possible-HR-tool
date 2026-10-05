import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { createUser, type UserCreateResponse, type UserRole } from '../api/users'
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
  const [result, setResult] = useState<UserCreateResponse | null>(null)
  const [copied, setCopied] = useState(false)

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

  async function copyPassword() {
    if (!result) return
    try {
      await navigator.clipboard.writeText(result.temporary_password)
      setCopied(true)
    } catch {
      // clipboard access can be denied by the browser — the password is still visible to copy manually
    }
  }

  if (result) {
    return (
      <Modal title="Login Created" onClose={onClose}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ fontSize: 14 }}>
            A login was created for <strong>{result.user.email}</strong>.
          </div>
          <div style={{ background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 8, padding: '14px 16px' }}>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.03em', marginBottom: 6 }}>
              Temporary Password
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <code style={{ fontSize: 15, fontWeight: 600, fontFamily: 'monospace' }}>{result.temporary_password}</code>
              <button type="button" className="ghost-btn" style={{ padding: '4px 10px', fontSize: 12 }} onClick={copyPassword}>
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
          <div className="badge warn" style={{ width: '100%', boxSizing: 'border-box' }}>
            This won't be shown again — share it with {result.user.email} now through whatever channel you'd normally use.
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
