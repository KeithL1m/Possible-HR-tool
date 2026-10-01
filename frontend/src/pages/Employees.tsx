import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { listEmployees } from '../api/employees'
import { listDepartments, type Department } from '../api/departments'
import { AddEmployeeModal } from '../components/AddEmployeeModal'
import { PageHeader } from '../components/PageHeader'
import { useAuth } from '../context/useAuth'
import { formatDate } from '../lib/formatDate'

const EMPTY_DEPARTMENTS: Department[] = []

export default function Employees() {
  const { role } = useAuth()
  const canManage = role === 'admin' || role === 'manager'
  const queryClient = useQueryClient()

  const employeesQuery = useQuery({ queryKey: ['employees'], queryFn: listEmployees })
  const departmentsQuery = useQuery({ queryKey: ['departments'], queryFn: listDepartments })

  const [search, setSearch] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [showAddModal, setShowAddModal] = useState(false)

  const departments = departmentsQuery.data ?? EMPTY_DEPARTMENTS
  const departmentNameById = useMemo(
    () => new Map(departments.map((d) => [d.id, d.name])),
    [departments],
  )

  const employees = employeesQuery.data ?? []
  const filteredEmployees = employees.filter((emp) => {
    const matchesSearch = `${emp.first_name} ${emp.last_name}`.toLowerCase().includes(search.toLowerCase())
    const matchesDept = !departmentFilter || emp.department_id === departmentFilter
    return matchesSearch && matchesDept
  })

  return (
    <>
      <PageHeader title="Employees">
        <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
          {employeesQuery.isLoading ? '…' : `${employees.length} people across ${departments.length} departments`}
        </div>
      </PageHeader>

      <main style={{ flexGrow: 1, overflow: 'auto', padding: 32, display: 'flex', flexDirection: 'column', gap: 20, boxSizing: 'border-box' }}>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
          <div style={{ position: 'relative', flexGrow: 1, maxWidth: 320 }}>
            <label htmlFor="emp-search" className="sr-only">
              Search employees
            </label>
            <input
              id="emp-search"
              type="text"
              placeholder="Search employees..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ width: '100%', boxSizing: 'border-box', padding: '9px 12px', border: '1px solid var(--border)', borderRadius: 8, fontSize: 14, fontFamily: 'inherit' }}
            />
          </div>
          <select
            value={departmentFilter}
            onChange={(e) => setDepartmentFilter(e.target.value)}
            style={{ padding: '9px 14px', border: '1px solid var(--border)', borderRadius: 8, background: 'var(--surface)', fontSize: 14, fontFamily: 'inherit' }}
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <div style={{ flexGrow: 1 }} />
          {canManage && (
            <button type="button" className="btn-primary" onClick={() => setShowAddModal(true)}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 5v14M5 12h14" />
              </svg>
              Add Employee
            </button>
          )}
        </div>

        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 12, overflow: 'hidden', flexGrow: 1 }}>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Job Title</th>
                <th>Department</th>
                <th>Status</th>
                <th>Hire Date</th>
              </tr>
            </thead>
            <tbody>
              {filteredEmployees.map((emp) => (
                <tr key={emp.id}>
                  <td>
                    <Link to={`/employees/${emp.id}`} style={{ display: 'flex', alignItems: 'center', gap: 10, fontWeight: 600 }}>
                      <div
                        style={{
                          width: 28,
                          height: 28,
                          borderRadius: '50%',
                          background: 'var(--accent-soft)',
                          color: 'var(--accent-dark)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: 11,
                          fontWeight: 700,
                          flexShrink: 0,
                        }}
                      >
                        {emp.first_name[0]}
                        {emp.last_name[0]}
                      </div>
                      {emp.first_name} {emp.last_name}
                    </Link>
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>{emp.job_title}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>
                    {emp.department_id ? (departmentNameById.get(emp.department_id) ?? '—') : '—'}
                  </td>
                  <td>
                    <span className={`badge ${emp.status === 'active' ? 'success' : 'neutral'}`}>
                      {emp.status === 'active' ? 'Active' : 'Terminated'}
                    </span>
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>{formatDate(emp.hire_date)}</td>
                </tr>
              ))}
              {filteredEmployees.length === 0 && !employeesQuery.isLoading && (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                    No employees found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </main>

      {showAddModal && (
        <AddEmployeeModal
          departments={departments}
          onClose={() => setShowAddModal(false)}
          onCreated={() => {
            queryClient.invalidateQueries({ queryKey: ['employees'] })
            setShowAddModal(false)
          }}
        />
      )}
    </>
  )
}
