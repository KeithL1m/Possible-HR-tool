export function formatRelativeTime(isoString: string): string {
  const date = new Date(isoString)
  const diffSeconds = Math.round((date.getTime() - Date.now()) / 1000)
  const diffMinutes = Math.round(diffSeconds / 60)
  const diffHours = Math.round(diffMinutes / 60)
  const diffDays = Math.round(diffHours / 24)

  const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })

  if (Math.abs(diffSeconds) < 60) return rtf.format(diffSeconds, 'second')
  if (Math.abs(diffMinutes) < 60) return rtf.format(diffMinutes, 'minute')
  if (Math.abs(diffHours) < 24) return rtf.format(diffHours, 'hour')
  return rtf.format(diffDays, 'day')
}

const ACTION_LABELS: Record<string, string> = {
  'employee.created': 'New employee added',
  'employee.updated': 'Employee record updated',
  'leave_request.approved': 'Leave request approved',
  'leave_request.rejected': 'Leave request rejected',
  'overtime_request.approved': 'Overtime request approved',
  'overtime_request.rejected': 'Overtime request rejected',
}

export function formatActionLabel(action: string): string {
  return ACTION_LABELS[action] ?? action.replace(/[._]/g, ' ')
}
