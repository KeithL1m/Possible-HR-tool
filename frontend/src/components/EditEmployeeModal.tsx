import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { updateEmployee, type Employee } from '../api/employees'
import type { Department } from '../api/departments'
import { Modal } from './Modal'

interface Props {
  employee: Employee
  departments: Department[]
  onClose: () => void
  onUpdated: () => void
}

const labelStyle: CSSProperties = { fontSize: 13, fontWeight: 600 }
const inputStyle: CSSProperties = {
  display: 'block',
  width: '100%',
  marginTop: 6,
  padding: '10px 12px',
  border: '1px solid var(--border)',
  borderRadius: 8,
  fontSize: 14,
  fontFamily: 'inherit',
  boxSizing: 'border-box',
}

export function EditEmployeeModal({ employee, departments, onClose, onUpdated }: Props) {
  const [firstName, setFirstName] = useState(employee.first_name)
  const [lastName, setLastName] = useState(employee.last_name)
  const [jobTitle, setJobTitle] = useState(employee.job_title)
  const [departmentId, setDepartmentId] = useState(employee.department_id ?? '')
  const [status, setStatus] = useState(employee.status)
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      updateEmployee(employee.id, {
        first_name: firstName,
        last_name: lastName,
        job_title: jobTitle,
        department_id: departmentId || null,
        status,
      }),
    onSuccess: onUpdated,
    onError: () => setError('Could not save changes — check the fields and try again.'),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <Modal title="Edit Employee" onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && <div className="badge warn">{error}</div>}
        <label style={labelStyle}>
          First Name
          <input required value={firstName} onChange={(e) => setFirstName(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Last Name
          <input required value={lastName} onChange={(e) => setLastName(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Job Title
          <input required value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Department
          <select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} style={inputStyle}>
            <option value="">No department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        <label style={labelStyle}>
          Status
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as Employee['status'])}
            style={inputStyle}
          >
            <option value="active">Active</option>
            <option value="terminated">Terminated</option>
          </select>
        </label>
        <button type="submit" className="btn-primary" disabled={mutation.isPending} style={{ justifyContent: 'center', marginTop: 8 }}>
          {mutation.isPending ? 'Saving…' : 'Save Changes'}
        </button>
      </form>
    </Modal>
  )
}
