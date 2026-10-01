export function formatTime(isoString: string): string {
  return new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' }).format(new Date(isoString))
}

export function formatDurationHours(hours: number): string {
  const totalMinutes = Math.round(hours * 60)
  const h = Math.floor(totalMinutes / 60)
  const m = totalMinutes % 60
  if (h === 0) return `${m}m`
  if (m === 0) return `${h}h`
  return `${h}h ${m}m`
}

export function formatDurationBetween(startIso: string, endIso: string): string {
  const ms = new Date(endIso).getTime() - new Date(startIso).getTime()
  return formatDurationHours(ms / 1000 / 60 / 60)
}

export function isSameDay(isoString: string, reference: Date): boolean {
  const date = new Date(isoString)
  return (
    date.getFullYear() === reference.getFullYear() &&
    date.getMonth() === reference.getMonth() &&
    date.getDate() === reference.getDate()
  )
}

// For a recent-entries table: "Today" / "Yesterday" / weekday name / short date.
export function formatEntryDate(isoString: string): string {
  const date = new Date(isoString)
  const dateMidnight = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
  const todayMidnight = new Date().setHours(0, 0, 0, 0)
  const diffDays = Math.round((todayMidnight - dateMidnight) / 86400000)

  if (diffDays === 0) return 'Today'
  if (diffDays === 1) return 'Yesterday'
  if (diffDays > 1 && diffDays < 7) return new Intl.DateTimeFormat('en-US', { weekday: 'long' }).format(date)
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(date)
}

// For "Monday" / "Tuesday" labels from a pure "YYYY-MM-DD" timesheet day.
export function formatWeekday(isoDate: string): string {
  const date = new Date(`${isoDate}T00:00:00`)
  return new Intl.DateTimeFormat('en-US', { weekday: 'long' }).format(date)
}
