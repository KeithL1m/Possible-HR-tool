import { isAxiosError } from 'axios'

export function getErrorMessage(error: unknown, fallback: string): string {
  if (isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') {
      return detail
    }
    // FastAPI/Pydantic validation errors (422) come back as a list of
    // {msg, loc, ...} objects rather than a plain string — surface the
    // first one instead of falling back to a fallback message that may
    // actively mislead (e.g. a too-short password read as a wrong-password
    // or expired-token error).
    if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
      return detail[0].msg
    }
  }
  return fallback
}
