import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deleteDepartment, listDepartments, type Department } from '../api/departments'
import { listEmployees } from '../api/employees'
import { DepartmentModal } from '../components/DepartmentModal'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { formatDate } from '../lib/formatDate'

export default function Departments() {
  const { role } = useAuth()
  const isAdmin = role === 'admin'
  const queryClient = useQueryClient()

  const departmentsQuery = useQuery({ queryKey: ['departments'], queryFn: listDepartments })
  const employeesQuery = useQuery({ queryKey: ['employees'], queryFn: listEmployees })

  const [showAddModal, setShowAddModal] = useState(false)
  const [editingDepartment, setEditingDepartment] = useState<Department | null>(null)

  const departments = departmentsQuery.data ?? []
  const employees = employeesQuery.data ?? []
  const employeeById = new Map(employees.map((e) => [e.id, e]))

  const deleteMutation = useMutation({
    mutationFn: deleteDepartment,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['departments'] }),
  })

  function handleDelete(dept: Department) {
    if (window.confirm(`Delete "${dept.name}"? This cannot be undone.`)) {
      deleteMutation.mutate(dept.id)
    }
  }

  function invalidateAndClose() {
    queryClient.invalidateQueries({ queryKey: ['departments'] })
    setShowAddModal(false)
    setEditingDepartment(null)
  }

  return (
    <>
      <PageHeader title="Departments">
        {isAdmin && (
          <button type="button" className="btn-primary" onClick={() => setShowAddModal(true)}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Add Department
          </button>
        )}
      </PageHeader>

      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, boxSizing: 'border-box' }}>
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden' }}>
          <table>
            <thead>
              <tr>
                <th>Department</th>
                <th>Manager</th>
                <th>Employees</th>
                <th>Created</th>
                {isAdmin && <th></th>}
              </tr>
            </thead>
            <tbody>
              {departments.map((dept) => {
                const manager = dept.manager_employee_id ? employeeById.get(dept.manager_employee_id) : null
                const employeeCount = employees.filter((e) => e.department_id === dept.id).length
                return (
                  <tr key={dept.id}>
                    <td style={{ fontWeight: 600 }}>{dept.name}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>
                      {manager ? `${manager.first_name} ${manager.last_name}` : '— unassigned'}
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>{employeeCount}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{formatDate(dept.created_at.slice(0, 10))}</td>
                    {isAdmin && (
                      <td style={{ textAlign: 'right' }}>
                        <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end' }}>
                          <button
                            type="button"
                            aria-label={`Edit ${dept.name}`}
                            onClick={() => setEditingDepartment(dept)}
                            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-secondary)', padding: 4, display: 'inline-flex' }}
                          >
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M12 20h9" />
                              <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
                            </svg>
                          </button>
                          <button
                            type="button"
                            aria-label={`Delete ${dept.name}`}
                            onClick={() => handleDelete(dept)}
                            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-secondary)', padding: 4, display: 'inline-flex' }}
                          >
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M3 6h18" />
                              <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                              <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                            </svg>
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                )
              })}
              {departments.length === 0 && !departmentsQuery.isLoading && (
                <tr>
                  <td colSpan={isAdmin ? 5 : 4} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                    No departments yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          {departments.length > 0 && (
            <div style={{ borderTop: '1px solid var(--border)', padding: '12px 16px', fontSize: 13, color: 'var(--text-secondary)' }}>
              {departments.length} department{departments.length === 1 ? '' : 's'}
            </div>
          )}
        </div>
      </main>

      {showAddModal && (
        <DepartmentModal employees={employees} onClose={() => setShowAddModal(false)} onSaved={invalidateAndClose} />
      )}
      {editingDepartment && (
        <DepartmentModal
          department={editingDepartment}
          employees={employees}
          onClose={() => setEditingDepartment(null)}
          onSaved={invalidateAndClose}
        />
      )}
    </>
  )
}
