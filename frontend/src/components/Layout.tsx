import { Outlet } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import { Sidebar } from './Sidebar'
import { VerifyEmailBanner } from './VerifyEmailBanner'

export function Layout() {
  const { emailVerified } = useAuth()

  return (
    <div style={{ display: 'flex', height: '100vh', background: 'var(--bg)', overflow: 'hidden' }}>
      <Sidebar />
      <div style={{ display: 'flex', flexDirection: 'column', flexGrow: 1, minWidth: 0, height: '100%' }}>
        {!emailVerified && <VerifyEmailBanner />}
        <Outlet />
      </div>
    </div>
  )
}
