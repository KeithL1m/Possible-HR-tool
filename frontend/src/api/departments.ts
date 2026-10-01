import { apiClient } from './client'

export interface Department {
  id: string
  name: string
  manager_employee_id: string | null
  created_at: string
}

export interface DepartmentInput {
  name: string
  manager_employee_id?: string | null
}

export async function listDepartments(): Promise<Department[]> {
  const { data } = await apiClient.get<Department[]>('/departments')
  return data
}

export async function createDepartment(input: DepartmentInput): Promise<Department> {
  const { data } = await apiClient.post<Department>('/departments', input)
  return data
}

export async function updateDepartment(id: string, input: DepartmentInput): Promise<Department> {
  const { data } = await apiClient.patch<Department>(`/departments/${id}`, input)
  return data
}

export async function deleteDepartment(id: string): Promise<void> {
  await apiClient.delete(`/departments/${id}`)
}
