import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Navigate } from 'react-router-dom'
import { getMyOrganization, updateMyOrganization, type Organization } from '../api/organizations'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { getErrorMessage } from '../lib/getErrorMessage'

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

function OrganizationSettingsForm({ organization }: { organization: Organization }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(organization.name)
  const [overtimeThresholdHours, setOvertimeThresholdHours] = useState(
    String(organization.overtime_threshold_hours),
  )
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      updateMyOrganization({ name, overtime_threshold_hours: Number(overtimeThresholdHours) }),
    onSuccess: (updated) => {
      queryClient.setQueryData(['organization'], updated)
      setSaved(true)
    },
    onError: (err) => setError(getErrorMessage(err, 'Could not save changes — check the fields and try again.')),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '24px 28px', maxWidth: 680 }}>
      <h2 style={{ fontSize: 15 }}>Organization</h2>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4, marginBottom: 18 }}>
        These settings apply to everyone in your workspace.
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {error && <div className="badge warn">{error}</div>}
        {saved && <div className="badge success" style={{ alignSelf: 'flex-start' }}>Settings saved</div>}

        <label style={labelStyle}>
          Organization Name
          <input
            required
            value={name}
            onChange={(e) => {
              setName(e.target.value)
              setSaved(false)
            }}
            style={inputStyle}
          />
        </label>

        <div>
          <div style={labelStyle}>Workspace URL</div>
          <div style={{ marginTop: 6, padding: '10px 12px', border: '1px solid var(--border)', borderRadius: 8, background: 'var(--neutral-bg)', color: 'var(--text-secondary)', fontSize: 14 }}>
            {organization.slug}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
            Contact support to change your workspace URL.
          </div>
        </div>

        <div>
          <label style={labelStyle}>
            Overtime Threshold (hours / week)
            <input
              required
              type="number"
              min={1}
              max={168}
              value={overtimeThresholdHours}
              onChange={(e) => {
                setOvertimeThresholdHours(e.target.value)
                setSaved(false)
              }}
              style={{ ...inputStyle, width: 160 }}
            />
          </label>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 6 }}>
            Hours worked beyond this in a single week count as overtime on employee timesheets.
          </div>
        </div>

        <div>
          <button type="submit" disabled={mutation.isPending} className="btn-primary">
            {mutation.isPending ? 'Saving…' : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  )
}

export default function Settings() {
  const { role } = useAuth()
  const orgQuery = useQuery({ queryKey: ['organization'], queryFn: getMyOrganization })

  if (role !== 'admin') {
    return <Navigate to="/dashboard" replace />
  }

  return (
    <>
      <PageHeader title="Settings" />
      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        {orgQuery.isLoading && <div style={{ color: 'var(--text-secondary)' }}>Loading…</div>}
        {orgQuery.isError && <div className="badge warn">Could not load organization settings.</div>}
        {orgQuery.data && <OrganizationSettingsForm organization={orgQuery.data} />}
      </main>
    </>
  )
}
