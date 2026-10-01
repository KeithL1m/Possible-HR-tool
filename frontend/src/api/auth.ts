import { apiClient } from './client'

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export async function login(
  orgSlug: string,
  email: string,
  password: string,
): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/auth/login', {
    org_slug: orgSlug,
    email,
    password,
  })
  return data
}

// Re-checks the current user's own password without issuing new tokens — used
// as a step-up confirmation before revealing sensitive data, not for login.
// Throws (via axios) on a wrong password, same as any other failed request.
export async function verifyPassword(password: string): Promise<void> {
  await apiClient.post('/auth/verify-password', { password })
}
