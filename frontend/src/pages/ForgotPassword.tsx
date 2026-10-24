import { useState, type CSSProperties, type FormEvent } from 'react'
import { isAxiosError } from 'axios'
import { Link } from 'react-router-dom'
import { forgotPassword } from '../api/auth'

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

export default function ForgotPassword() {
  const [orgSlug, setOrgSlug] = useState('')
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [rateLimited, setRateLimited] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    setRateLimited(false)
    try {
      await forgotPassword(orgSlug, email)
      // The API never reveals whether the org/email exists, so the UI shows
      // the same confirmation either way.
      setSubmitted(true)
    } catch (err) {
      if (isAxiosError(err) && err.response?.status === 429) {
        // Rate-limiting doesn't leak account existence either — it's a
        // separate axis ("you're requesting too often"), safe to surface.
        setRateLimited(true)
      } else {
        setSubmitted(true)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
      <div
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
          <h1 style={{ fontSize: 19 }}>Reset your password</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>
            Enter your workspace and account email
          </p>
        </div>

        {rateLimited ? (
          <div className="badge warn" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            Too many requests. Please wait a while and try again.
          </div>
        ) : submitted ? (
          <div className="badge success" style={{ textAlign: 'center', width: '100%', boxSizing: 'border-box' }}>
            If that account exists, a password reset link has been sent to it.
          </div>
        ) : (
          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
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
            <button type="submit" disabled={submitting} className="btn-primary" style={{ justifyContent: 'center', marginTop: 8 }}>
              {submitting ? 'Sending…' : 'Send Reset Link'}
            </button>
          </form>
        )}

        <Link to="/login" style={{ textAlign: 'center', fontSize: 13, color: 'var(--text-secondary)' }}>
          Back to sign in
        </Link>
      </div>
    </div>
  )
}
