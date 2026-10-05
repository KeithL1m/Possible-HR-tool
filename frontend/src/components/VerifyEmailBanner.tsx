import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { resendVerification } from '../api/auth'
import { VerifyEmailModal } from './VerifyEmailModal'

export function VerifyEmailBanner() {
  const [showModal, setShowModal] = useState(false)
  const resendMutation = useMutation({ mutationFn: resendVerification })

  return (
    <>
      <div
        style={{
          flexShrink: 0,
          background: 'var(--warn-bg)',
          color: 'var(--warn-text)',
          padding: '10px 24px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 16,
          fontSize: 13,
        }}
      >
        <span>
          {resendMutation.isSuccess
            ? 'Verification email resent — check your inbox.'
            : 'Please verify your email address.'}
        </span>
        <div style={{ display: 'flex', gap: 8, flexShrink: 0 }}>
          <button
            type="button"
            className="ghost-btn"
            style={{ padding: '4px 10px', fontSize: 12 }}
            disabled={resendMutation.isPending}
            onClick={() => resendMutation.mutate()}
          >
            {resendMutation.isPending ? 'Sending…' : 'Resend Email'}
          </button>
          <button
            type="button"
            className="ghost-btn"
            style={{ padding: '4px 10px', fontSize: 12 }}
            onClick={() => setShowModal(true)}
          >
            Enter Code
          </button>
        </div>
      </div>

      {showModal && <VerifyEmailModal onClose={() => setShowModal(false)} />}
    </>
  )
}
