// All functions here work on plain "YYYY-MM-DD" strings as calendar dates,
// deliberately avoiding toISOString() for the output — converting a Date back
// to ISO re-expresses it in UTC, which can silently shift the calendar day
// depending on the viewer's timezone. Building the string from local
// year/month/day components instead keeps "the date the user picked" intact.

function toDateString(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function todayDateString(): string {
  return toDateString(new Date())
}

export function addDays(dateStr: string, days: number): string {
  const date = new Date(`${dateStr}T00:00:00`)
  date.setDate(date.getDate() + days)
  return toDateString(date)
}

export function mondayOf(dateStr: string): string {
  const date = new Date(`${dateStr}T00:00:00`)
  const dayOfWeek = date.getDay() // 0 = Sunday, 1 = Monday, ... 6 = Saturday
  const diff = dayOfWeek === 0 ? -6 : 1 - dayOfWeek
  date.setDate(date.getDate() + diff)
  return toDateString(date)
}
