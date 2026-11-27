import { useState, type CSSProperties, type FormEvent } from 'react'
import { isAxiosError } from 'axios'
import { Link, useNavigate } from 'react-router-dom'
import { setDeviceTrustToken } from '../api/tokenStorage'
import { MfaChallengeForm } from '../components/MfaChallengeForm'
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
}

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [orgSlug, setOrgSlug] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [mfaChallengeToken, setMfaChallengeToken] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const result = await login(orgSlug, email, password)
      if (result.mfaRequired) {
        setMfaChallengeToken(result.mfaChallengeToken)
      } else {
        navigate('/dashboard')
      }
    } catch (err) {
      if (isAxiosError(err) && err.response?.status === 429) {
        setError('Too many failed attempts. Please wait a few minutes and try again.')
      } else {
        setError('Invalid organization, email, or password')
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (mfaChallengeToken) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <MfaChallengeForm
          mfaChallengeToken={mfaChallengeToken}
          showRememberDevice
          onSuccess={(deviceTrustToken) => {
            if (deviceTrustToken) {
              setDeviceTrustToken(orgSlug, email, deviceTrustToken)
            }
            navigate('/dashboard')
          }}
          onCancel={() => setMfaChallengeToken(null)}
        />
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
          width: 360,
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
          boxSizing: 'border-box',
        }}
      >
        <div style={{ textAlign: 'center' }}>
          <div
            style={{
              width: 44,
              height: 44,
              borderRadius: 10,
              background: 'var(--accent)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              fontFamily: 'var(--font-heading)',
              fontWeight: 700,
              fontSize: 20,
              margin: '0 auto 12px',
            }}
          >
            H
          </div>
          <h1 style={{ fontSize: 19 }}>Sign in</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>
            Enter your workspace credentials
          </p>
        </div>

        {error && (
          <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            {error}
          </div>
        )}

        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Organization
          <input
            value={orgSlug}
            onChange={(e) => setOrgSlug(e.target.value)}
            placeholder="acme"
            required
            style={inputStyle}
          />
        </label>
        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            style={inputStyle}
          />
        </label>
        <label style={{ fontSize: 13, fontWeight: 600 }}>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            style={inputStyle}
          />
        </label>

        <button type="submit" disabled={submitting} className="btn-primary" style={{ justifyContent: 'center', marginTop: 8 }}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>

        <Link to="/forgot-password" style={{ textAlign: 'center', fontSize: 13, color: 'var(--text-secondary)' }}>
          Forgot password?
        </Link>
      </form>
    </div>
  )
}
