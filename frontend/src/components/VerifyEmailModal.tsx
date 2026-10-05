import { useState, type FormEvent } from 'react'
import { useAuth } from '../context/useAuth'
import { getErrorMessage } from '../lib/getErrorMessage'
import { Modal } from './Modal'

interface Props {
  onClose: () => void
}

export function VerifyEmailModal({ onClose }: Props) {
  const { verifyEmail } = useAuth()
  const [token, setToken] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await verifyEmail(token.trim())
      onClose()
    } catch (err) {
      setError(getErrorMessage(err, 'That verification code is invalid or has expired.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal title="Verify Your Email" onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
          Paste the verification code from the email we sent you.
        </p>
        {error && <div className="badge warn">{error}</div>}
        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Verification Code
          <input
            value={token}
            onChange={(e) => setToken(e.target.value)}
            required
            style={{
              display: 'block',
              width: '100%',
              marginTop: 6,
              padding: '10px 12px',
              border: '1px solid var(--border)',
              borderRadius: 8,
              fontSize: 14,
              fontFamily: 'inherit',
              boxSizing: 'border-box',
            }}
          />
        </label>
        <button type="submit" disabled={submitting} className="btn-primary" style={{ justifyContent: 'center' }}>
          {submitting ? 'Verifying…' : 'Verify'}
        </button>
      </form>
    </Modal>
  )
}
