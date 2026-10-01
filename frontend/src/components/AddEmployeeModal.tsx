import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { createEmployee } from '../api/employees'
import type { Department } from '../api/departments'
import { Modal } from './Modal'

interface Props {
  departments: Department[]
  onClose: () => void
  onCreated: () => void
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

export function AddEmployeeModal({ departments, onClose, onCreated }: Props) {
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [hireDate, setHireDate] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: createEmployee,
    onSuccess: onCreated,
    onError: () => setError('Could not create employee — check the fields and try again.'),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate({
      first_name: firstName,
      last_name: lastName,
      job_title: jobTitle,
      hire_date: hireDate,
      department_id: departmentId || null,
    })
  }

  return (
    <Modal title="Add Employee" onClose={onClose}>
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
          Hire Date
          <input required type="date" value={hireDate} onChange={(e) => setHireDate(e.target.value)} style={inputStyle} />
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
        <button type="submit" className="btn-primary" disabled={mutation.isPending} style={{ justifyContent: 'center', marginTop: 8 }}>
          {mutation.isPending ? 'Creating…' : 'Create Employee'}
        </button>
      </form>
    </Modal>
  )
}
