import { useState, type CSSProperties, type FormEvent } from 'react'
import { isAxiosError } from 'axios'
import { useAuth } from '../context/useAuth'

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
  letterSpacing: '0.1em',
  textAlign: 'center',
}

interface Props {
  mfaChallengeToken: string
  onSuccess: (deviceTrustToken: string | null) => void
  onCancel: () => void
  cancelLabel?: string
  // Omit on flows where there's no org/email in scope to key a stored
  // device-trust token by (e.g. the reset-password page) — the checkbox
  // simply won't be offered there, rather than silently doing nothing.
  showRememberDevice?: boolean
}

export function MfaChallengeForm({
  mfaChallengeToken,
  onSuccess,
  onCancel,
  cancelLabel = 'Back to sign in',
  showRememberDevice = false,
}: Props) {
  const { completeMfaLogin } = useAuth()
  const [code, setCode] = useState('')
  const [useRecoveryCode, setUseRecoveryCode] = useState(false)
  const [rememberDevice, setRememberDevice] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const deviceTrustToken = await completeMfaLogin(mfaChallengeToken, code.trim(), rememberDevice)
      onSuccess(deviceTrustToken)
    } catch (err) {
      if (isAxiosError(err) && err.response?.status === 429) {
        setError('Too many failed attempts. Please wait a few minutes and try again.')
      } else {
        setError(useRecoveryCode ? 'Invalid recovery code' : 'Invalid code')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      style={{
        background: 'var(--surface)',
        border: '1px solid var(--border)',
        borderRadius: 16,
        padding: '40px 36px',
        width: 360,
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
        boxSizing: 'border-box',
      }}
    >
      <div style={{ textAlign: 'center' }}>
        <h1 style={{ fontSize: 19 }}>Two-factor authentication</h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>
          {useRecoveryCode
            ? 'Enter one of your saved recovery codes.'
            : 'Enter the 6-digit code from your authenticator app.'}
        </p>
      </div>

      {error && (
        <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
          {error}
        </div>
      )}

      <label style={{ fontSize: 13, fontWeight: 600 }}>
        {useRecoveryCode ? 'Recovery code' : 'Code'}
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder={useRecoveryCode ? 'xxxxxxxx-xxxxxxxx' : '000000'}
          required
          autoFocus
          style={inputStyle}
        />
      </label>

      {showRememberDevice && (
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--text-secondary)' }}>
          <input
            type="checkbox"
            checked={rememberDevice}
            onChange={(e) => setRememberDevice(e.target.checked)}
          />
          Trust this device for 30 days
        </label>
      )}

      <button type="submit" disabled={submitting} className="btn-primary" style={{ justifyContent: 'center' }}>
        {submitting ? 'Verifying…' : 'Verify'}
      </button>

      <button
        type="button"
        className="ghost-btn"
        style={{ justifyContent: 'center' }}
        onClick={() => {
          setUseRecoveryCode((v) => !v)
          setCode('')
          setError(null)
        }}
      >
        {useRecoveryCode ? 'Use authenticator code instead' : 'Use a recovery code instead'}
      </button>

      <button type="button" onClick={onCancel} style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', fontSize: 13, cursor: 'pointer' }}>
        {cancelLabel}
      </button>
    </form>
  )
}
