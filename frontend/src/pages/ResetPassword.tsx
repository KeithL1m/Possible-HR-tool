import { useEffect, useState, type CSSProperties, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { MfaChallengeForm } from '../components/MfaChallengeForm'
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

export default function ResetPassword() {
  const { resetPassword } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token') ?? ''
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [succeeded, setSucceeded] = useState(false)
  const [mfaChallengeToken, setMfaChallengeToken] = useState<string | null>(null)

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
      const result = await resetPassword(token, newPassword)
      if (result.mfaRequired) {
        setMfaChallengeToken(result.mfaChallengeToken)
      } else {
        setSucceeded(true)
      }
    } catch (err) {
      setError(getErrorMessage(err, 'This reset link is invalid or has expired — request a new one.'))
    } finally {
      setSubmitting(false)
    }
  }

  if (mfaChallengeToken) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <MfaChallengeForm
          mfaChallengeToken={mfaChallengeToken}
          onSuccess={() => setSucceeded(true)}
          onCancel={() => setMfaChallengeToken(null)}
          cancelLabel="Back"
        />
      </div>
    )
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
          <div className="badge success">Password reset</div>
          <h1 style={{ fontSize: 19 }}>You're all set</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
            Your password has been changed and you're signed in. Taking you to your dashboard…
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
          <h1 style={{ fontSize: 19 }}>Choose a new password</h1>
        </div>

        {!token && (
          <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            This link is missing its reset token — check the link in your email.
          </div>
        )}

        {error && (
          <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            {error}
          </div>
        )}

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

        <button
          type="submit"
          disabled={submitting || !token}
          className="btn-primary"
          style={{ justifyContent: 'center', marginTop: 8 }}
        >
          {submitting ? 'Saving…' : 'Set New Password'}
        </button>
      </form>
    </div>
  )
}
