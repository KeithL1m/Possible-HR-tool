import { apiClient } from './client'

export interface EmployeePersonalInfo {
  personal_email: string | null
  phone_number: string | null
  address: string | null
  date_of_birth: string | null
  emergency_contact_name: string | null
  emergency_contact_phone: string | null
}

export type EmployeePersonalInfoInput = Partial<EmployeePersonalInfo>

export async function getEmployeePersonalInfo(employeeId: string): Promise<EmployeePersonalInfo> {
  const { data } = await apiClient.get<EmployeePersonalInfo>(`/employees/${employeeId}/personal-info`)
  return data
}

export async function updateEmployeePersonalInfo(
  employeeId: string,
  input: EmployeePersonalInfoInput,
): Promise<EmployeePersonalInfo> {
  const { data } = await apiClient.patch<EmployeePersonalInfo>(
    `/employees/${employeeId}/personal-info`,
    input,
  )
  return data
}

export async function getMyPersonalInfo(): Promise<EmployeePersonalInfo> {
  const { data } = await apiClient.get<EmployeePersonalInfo>('/employees/me/personal-info')
  return data
}

export async function updateMyPersonalInfo(
  input: EmployeePersonalInfoInput,
): Promise<EmployeePersonalInfo> {
  const { data } = await apiClient.patch<EmployeePersonalInfo>(
    '/employees/me/personal-info',
    input,
  )
  return data
}
