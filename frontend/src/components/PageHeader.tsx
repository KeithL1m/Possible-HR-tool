import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  children?: ReactNode
}

export function PageHeader({ title, children }: PageHeaderProps) {
  return (
    <header
      style={{
        height: 72,
        flexShrink: 0,
        borderBottom: '1px solid var(--border)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 32px',
        background: 'var(--surface)',
        boxSizing: 'border-box',
      }}
    >
      <h1 style={{ fontSize: 18 }}>{title}</h1>
      {children}
    </header>
  )
}
