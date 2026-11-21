import { apiClient } from './client'

export interface MfaStatus {
  mfa_enabled: boolean
}

export interface MfaEnrollment {
  secret: string
  otpauth_uri: string
}

export async function getMfaStatus(): Promise<MfaStatus> {
  const { data } = await apiClient.get<MfaStatus>('/auth/mfa/status')
  return data
}

export async function enrollMfa(): Promise<MfaEnrollment> {
  const { data } = await apiClient.post<MfaEnrollment>('/auth/mfa/enroll')
  return data
}

export async function confirmMfaEnrollment(code: string): Promise<string[]> {
  const { data } = await apiClient.post<{ recovery_codes: string[] }>('/auth/mfa/confirm', {
    code,
  })
  return data.recovery_codes
}

export async function disableMfa(password: string): Promise<void> {
  await apiClient.post('/auth/mfa/disable', { password })
}
