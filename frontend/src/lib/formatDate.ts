export function formatDate(isoDate: string): string {
  // Treat as local midnight, not UTC — otherwise a pure "YYYY-MM-DD" date can
  // display as the previous day depending on the viewer's timezone.
  const date = new Date(`${isoDate}T00:00:00`)
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' }).format(date)
}
