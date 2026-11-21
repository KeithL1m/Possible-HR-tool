import { useEffect, useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import QRCode from 'qrcode'
import {
  confirmMfaEnrollment,
  disableMfa,
  enrollMfa,
  getMfaStatus,
  type MfaEnrollment,
} from '../api/mfa'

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

function EnrollFlow({ onDone }: { onDone: () => void }) {
  const [enrollment, setEnrollment] = useState<MfaEnrollment | null>(null)
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [savedConfirmed, setSavedConfirmed] = useState(false)

  const enrollMutation = useMutation({
    mutationFn: enrollMfa,
    onSuccess: async (data) => {
      setEnrollment(data)
      setQrDataUrl(await QRCode.toDataURL(data.otpauth_uri))
    },
  })

  const confirmMutation = useMutation({
    mutationFn: (code: string) => confirmMfaEnrollment(code),
    onSuccess: (codes) => setRecoveryCodes(codes),
    onError: () => setError('Invalid code — check your authenticator app and try again.'),
  })

  useEffect(() => {
    enrollMutation.mutate()
    // Only on mount — re-enrolling is a deliberate action elsewhere, not an effect dependency.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    confirmMutation.mutate(code.trim())
  }

  if (recoveryCodes) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div className="badge success">Two-factor authentication enabled</div>
        <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
          Save these recovery codes somewhere safe. Each one can be used once to sign in if you
          lose access to your authenticator app. They won't be shown again.
        </p>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
            gap: 8,
            background: 'var(--bg)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            padding: 16,
            fontFamily: 'monospace',
            fontSize: 13,
          }}
        >
          {recoveryCodes.map((rc) => (
            <div key={rc}>{rc}</div>
          ))}
        </div>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
          <input
            type="checkbox"
            checked={savedConfirmed}
            onChange={(e) => setSavedConfirmed(e.target.checked)}
          />
          I've saved these recovery codes
        </label>
        <button type="button" className="btn-primary" disabled={!savedConfirmed} onClick={onDone}>
          Done
        </button>
      </div>
    )
  }

  if (!enrollment) {
    return <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>
  }

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
        Scan this with an authenticator app (Google Authenticator, Authy, 1Password, etc.), then
        enter the 6-digit code it shows.
      </p>
      {qrDataUrl && <img src={qrDataUrl} alt="MFA enrollment QR code" style={{ width: 180, height: 180 }} />}
      <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
        Can't scan it? Enter this code manually: <code style={{ fontWeight: 600 }}>{enrollment.secret}</code>
      </div>
      {error && <div className="badge warn">{error}</div>}
      <label style={{ fontSize: 13, fontWeight: 600 }}>
        6-digit code
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          required
          autoFocus
          style={inputStyle}
        />
      </label>
      <button type="submit" className="btn-primary" disabled={confirmMutation.isPending}>
        {confirmMutation.isPending ? 'Verifying…' : 'Confirm'}
      </button>
    </form>
  )
}

function DisableFlow({ onCancel, onDone }: { onCancel: () => void; onDone: () => void }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () => disableMfa(password),
    onSuccess: onDone,
    onError: () => setError('Incorrect password'),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
        Enter your password to turn off two-factor authentication.
      </p>
      {error && <div className="badge warn">{error}</div>}
      <label style={{ fontSize: 13, fontWeight: 600 }}>
        Password
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          autoFocus
          style={inputStyle}
        />
      </label>
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending}>
          {mutation.isPending ? 'Disabling…' : 'Disable two-factor authentication'}
        </button>
        <button type="button" className="ghost-btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}

export function MfaSetupPanel() {
  const queryClient = useQueryClient()
  const [mode, setMode] = useState<'idle' | 'enroll' | 'disable'>('idle')
  const statusQuery = useQuery({ queryKey: ['mfa-status'], queryFn: getMfaStatus })

  function refreshStatus() {
    queryClient.invalidateQueries({ queryKey: ['mfa-status'] })
    setMode('idle')
  }

  if (statusQuery.isLoading) {
    return <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading…</div>
  }

  if (mode === 'enroll') {
    return <EnrollFlow onDone={refreshStatus} />
  }
  if (mode === 'disable') {
    return <DisableFlow onCancel={() => setMode('idle')} onDone={refreshStatus} />
  }

  const enabled = statusQuery.data?.mfa_enabled ?? false

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
      <div>
        <span className={`badge ${enabled ? 'success' : 'neutral'}`}>
          {enabled ? 'Enabled' : 'Not enabled'}
        </span>
        <p style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 8 }}>
          {enabled
            ? 'Your account requires a code from your authenticator app at sign-in.'
            : 'Add a second step at sign-in using an authenticator app.'}
        </p>
      </div>
      <button type="button" className="ghost-btn" onClick={() => setMode(enabled ? 'disable' : 'enroll')}>
        {enabled ? 'Disable' : 'Enable two-factor authentication'}
      </button>
    </div>
  )
}
