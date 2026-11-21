import { useEffect, useState, type CSSProperties, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import { getErrorMessage } from '../lib/getErrorMessage'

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

export default function ChangePassword() {
  const { changePassword, mustChangePassword } = useAuth()
  const navigate = useNavigate()
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [succeeded, setSucceeded] = useState(false)

  useEffect(() => {
    if (!succeeded) return
    const timer = setTimeout(() => navigate('/dashboard'), 1500)
    return () => clearTimeout(timer)
  }, [succeeded, navigate])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)

    if (newPassword !== confirmPassword) {
      setError('New password and confirmation do not match')
      return
    }

    setSubmitting(true)
    try {
      await changePassword(currentPassword, newPassword)
      setSucceeded(true)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not change your password — check your current password and try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  if (succeeded) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <div
          style={{
            background: 'var(--surface)',
            border: '1px solid var(--border)',
            borderRadius: 16,
            padding: '40px 36px',
            width: 380,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 12,
            textAlign: 'center',
            boxSizing: 'border-box',
          }}
        >
          <div className="badge success">Password changed</div>
          <h1 style={{ fontSize: 19 }}>You're all set</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
            Taking you to your dashboard…
          </p>
        </div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
      <form
        onSubmit={handleSubmit}
        style={{
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          borderRadius: 16,
          padding: '40px 36px',
          width: 380,
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
          boxSizing: 'border-box',
        }}
      >
        <div style={{ textAlign: 'center' }}>
          <h1 style={{ fontSize: 19 }}>Set a New Password</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>
            {mustChangePassword
              ? 'This account was created with a temporary password. Choose a new one to continue.'
              : 'Enter your current password and a new one.'}
          </p>
        </div>

        {error && (
          <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            {error}
          </div>
        )}

        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Current (Temporary) Password
          <input
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
            style={inputStyle}
          />
        </label>
        <label style={{ fontSize: 13, fontWeight: 600 }}>
          New Password
          <input
            type="password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
            minLength={12}
            style={inputStyle}
          />
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', fontWeight: 400, marginTop: 4 }}>
            At least 12 characters.
          </div>
        </label>
        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Confirm New Password
          <input
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            style={inputStyle}
          />
        </label>

        <button type="submit" disabled={submitting} className="btn-primary" style={{ justifyContent: 'center', marginTop: 8 }}>
          {submitting ? 'Saving…' : 'Set New Password'}
        </button>
      </form>
    </div>
  )
}
