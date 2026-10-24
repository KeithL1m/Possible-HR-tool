import { apiClient } from './client'

export interface Employee {
  id: string
  first_name: string
  last_name: string
  job_title: string
  hire_date: string
  department_id: string | null
  user_id: string | null
  status: 'active' | 'terminated'
}

export interface EmployeeCreateInput {
  first_name: string
  last_name: string
  job_title: string
  hire_date: string
  department_id?: string | null
  user_id?: string | null
}

export interface EmployeeUpdateInput {
  first_name?: string
  last_name?: string
  job_title?: string
  department_id?: string | null
  status?: 'active' | 'terminated'
}

export async function listEmployees(): Promise<Employee[]> {
  const { data } = await apiClient.get<Employee[]>('/employees')
  return data
}

export async function getEmployee(id: string): Promise<Employee> {
  const { data } = await apiClient.get<Employee>(`/employees/${id}`)
  return data
}

export async function getMyEmployee(): Promise<Employee> {
  const { data } = await apiClient.get<Employee>('/employees/me')
  return data
}

export async function createEmployee(input: EmployeeCreateInput): Promise<Employee> {
  const { data } = await apiClient.post<Employee>('/employees', input)
  return data
}

export async function updateEmployee(id: string, input: EmployeeUpdateInput): Promise<Employee> {
  const { data } = await apiClient.patch<Employee>(`/employees/${id}`, input)
  return data
}
