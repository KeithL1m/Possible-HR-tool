import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Navigate } from 'react-router-dom'
import { listMailbox } from '../api/devMailbox'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { formatRelativeTime } from '../lib/formatActivity'

export default function DevMailbox() {
  const { role } = useAuth()
  const queryClient = useQueryClient()

  const mailboxQuery = useQuery({
    queryKey: ['dev-mailbox'],
    queryFn: listMailbox,
    refetchInterval: 15_000,
  })

  if (role !== 'admin') {
    return <Navigate to="/dashboard" replace />
  }

  const emails = mailboxQuery.data ?? []

  return (
    <>
      <PageHeader title="Dev Mailbox">
        <button
          type="button"
          className="ghost-btn"
          onClick={() => queryClient.invalidateQueries({ queryKey: ['dev-mailbox'] })}
        >
          Refresh
        </button>
      </PageHeader>
      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        <div
          style={{
            border: '1px solid var(--warn-text)',
            background: 'var(--warn-bg)',
            color: 'var(--warn-text)',
            borderRadius: 12,
            padding: '14px 18px',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          DEV ONLY — no real email provider is wired up yet. Every password reset, email
          verification, and welcome email in the system shows up here instead of a real inbox.
          This page will be deleted once real email delivery exists; anyone who can see it can
          reset any account's password, so don't leave it reachable outside local development.
        </div>

        {mailboxQuery.isLoading && <div style={{ color: 'var(--text-secondary)' }}>Loading…</div>}
        {!mailboxQuery.isLoading && emails.length === 0 && (
          <div style={{ color: 'var(--text-secondary)' }}>No simulated emails sent yet.</div>
        )}

        {emails.map((email) => (
          <div
            key={email.id}
            style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '18px 22px' }}
          >
            <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12 }}>
              <div style={{ fontSize: 14, fontWeight: 700 }}>{email.subject}</div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', flexShrink: 0 }}>
                {formatRelativeTime(email.created_at)}
              </div>
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>To: {email.to_email}</div>
            <pre
              style={{
                marginTop: 12,
                padding: '12px 14px',
                background: 'var(--bg)',
                borderRadius: 8,
                fontSize: 13,
                fontFamily: 'monospace',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {email.body}
            </pre>
          </div>
        ))}
      </main>
    </>
  )
}
