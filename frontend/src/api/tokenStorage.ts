// Session tokens (access/refresh) used to live here in localStorage, but as
// of the httpOnly-cookies migration the backend issues them as httpOnly
// cookies instead — the browser attaches them automatically (see client.ts's
// withCredentials), and JS has no access to them at all anymore by design.

// "Remember this device" tokens are a separate, lower-stakes concern, kept
// in localStorage still — keyed per org+email so multiple accounts can be
// trusted on the same browser (e.g. the test accounts in this app) without
// colliding. A single httpOnly cookie can't replicate that multi-account
// keying, so this one deliberately stayed out of the cookie migration.
function deviceTrustKey(orgSlug: string, email: string): string {
  return `hr_tool_device_trust:${orgSlug}:${email.toLowerCase()}`
}

export function getDeviceTrustToken(orgSlug: string, email: string): string | null {
  return localStorage.getItem(deviceTrustKey(orgSlug, email))
}

export function setDeviceTrustToken(orgSlug: string, email: string, token: string): void {
  localStorage.setItem(deviceTrustKey(orgSlug, email), token)
}
