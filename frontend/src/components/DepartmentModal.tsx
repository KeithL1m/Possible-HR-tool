import { useState, type CSSProperties, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { createDepartment, updateDepartment, type Department } from '../api/departments'
import type { Employee } from '../api/employees'
import { Modal } from './Modal'

interface Props {
  department?: Department
  employees: Employee[]
  onClose: () => void
  onSaved: () => void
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

export function DepartmentModal({ department, employees, onClose, onSaved }: Props) {
  const isEditing = Boolean(department)
  const [name, setName] = useState(department?.name ?? '')
  const [managerId, setManagerId] = useState(department?.manager_employee_id ?? '')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () => {
      const input = { name, manager_employee_id: managerId || null }
      return isEditing ? updateDepartment(department!.id, input) : createDepartment(input)
    },
    onSuccess: onSaved,
    onError: () => setError('Could not save — check the fields and try again.'),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    mutation.mutate()
  }

  return (
    <Modal title={isEditing ? 'Edit Department' : 'Add Department'} onClose={onClose}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {error && <div className="badge warn">{error}</div>}
        <label style={labelStyle}>
          Name
          <input required value={name} onChange={(e) => setName(e.target.value)} style={inputStyle} />
        </label>
        <label style={labelStyle}>
          Manager
          <select value={managerId} onChange={(e) => setManagerId(e.target.value)} style={inputStyle}>
            <option value="">No manager assigned</option>
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>
                {emp.first_name} {emp.last_name}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="btn-primary" disabled={mutation.isPending} style={{ justifyContent: 'center', marginTop: 8 }}>
          {mutation.isPending ? 'Saving…' : isEditing ? 'Save Changes' : 'Create Department'}
        </button>
      </form>
    </Modal>
  )
}
