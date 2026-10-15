import { apiClient } from './client'

export interface SentEmail {
  id: string
  to_email: string
  subject: string
  body: string
  created_at: string
}

export async function listMailbox(): Promise<SentEmail[]> {
  const { data } = await apiClient.get<SentEmail[]>('/dev-mailbox')
  return data
}
