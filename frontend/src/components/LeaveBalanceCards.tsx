import type { LeaveBalance } from '../api/leaveRequests'

interface Props {
  balances: LeaveBalance[]
  isLoading: boolean
}

export function LeaveBalanceCards({ balances, isLoading }: Props) {
  // Unlimited types (allocated === null) have nothing numeric to show, so
  // they're left out of the balance cards entirely — they're still fully
  // selectable as a request type elsewhere, just not shown as a "balance."
  const limitedBalances = balances.filter(
    (b): b is typeof b & { allocated: number; available: number } => b.allocated !== null,
  )

  return (
    <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap' }}>
      {limitedBalances.map((balance) => (
        <div
          key={balance.leave_type_id}
          style={{ flex: '1 1 200px', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 8 }}
        >
          <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
            {balance.leave_type_name} Days Left
          </div>
          <div style={{ fontFamily: 'var(--font-heading)', fontSize: 32, fontWeight: 700 }}>
            {balance.available}
          </div>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
            of {balance.allocated} this year
          </div>
        </div>
      ))}
      {balances.length === 0 && !isLoading && (
        <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
          No leave types configured yet — ask an admin to add some on Settings.
        </div>
      )}
      {balances.length > 0 && limitedBalances.length === 0 && !isLoading && (
        <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
          All configured leave types are unlimited — nothing to track here.
        </div>
      )}
    </div>
  )
}
