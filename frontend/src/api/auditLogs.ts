import { apiClient } from './client'

export interface AuditLogEntry {
  id: string
  action: string
  entity_type: string
  entity_id: string
  actor_user_id: string | null
  actor_email: string | null
  created_at: string
}

export interface ListAuditLogsOptions {
  limit?: number
  entityType?: string
  entityId?: string
}

export async function listAuditLogs(options: ListAuditLogsOptions = {}): Promise<AuditLogEntry[]> {
  const { limit = 20, entityType, entityId } = options
  const { data } = await apiClient.get<AuditLogEntry[]>('/audit-logs', {
    params: { limit, entity_type: entityType, entity_id: entityId },
  })
  return data
}
