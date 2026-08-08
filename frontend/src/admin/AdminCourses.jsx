import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

const IcPlus = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
const IcX    = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>

export default function AdminCourses() {
  const [courses,    setCourses]    = useState([])
  const [faculties,  setFaculties]  = useState([])
  const [depts,      setDepts]      = useState([])
  const [loading,    setLoading]    = useState(true)
  const [filterFac,  setFilterFac]  = useState('')
  const [filterDept, setFilterDept] = useState('')

  // New course modal
  const [newOpen,   setNewOpen]   = useState(false)
  const [newFac,    setNewFac]    = useState('')
  const [newDept,   setNewDept]   = useState('')
  const [newDepts,  setNewDepts]  = useState([])
  const [newName,   setNewName]   = useState('')
  const [newCode,   setNewCode]   = useState('')
  const [newSem,    setNewSem]    = useState('Both')
  const [newSaving, setNewSaving] = useState(false)
  const [newError,  setNewError]  = useState('')

  // Edit course modal
  const [editOpen,   setEditOpen]   = useState(false)
  const [editCourse, setEditCourse] = useState(null)
  const [editName,   setEditName]   = useState('')
  const [editCode,   setEditCode]   = useState('')
  const [editSem,    setEditSem]    = useState('Both')
  const [editSaving, setEditSaving] = useState(false)

  const loadCourses = useCallback(() => {
    setLoading(true)
    const params = {}
    if (filterFac)  params.faculty    = filterFac
    if (filterDept) params.department = filterDept
    api.get('/institutions/courses/', { params })
      .then(r => setCourses(r.data?.results ?? r.data ?? []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [filterFac, filterDept])

  useEffect(() => { loadCourses() }, [loadCourses])

  useEffect(() => {
    api.get('/institutions/faculties/')
      .then(r => setFaculties(r.data?.results ?? r.data ?? []))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!filterFac) { setDepts([]); setFilterDept(''); return }
    api.get('/institutions/departments/', { params: { faculty: filterFac } })
      .then(r => setDepts(r.data?.results ?? r.data ?? []))
      .catch(() => {})
    setFilterDept('')
  }, [filterFac])

  useEffect(() => {
    if (!newFac) { setNewDepts([]); setNewDept(''); return }
    api.get('/institutions/departments/', { params: { faculty: newFac } })
      .then(r => setNewDepts(r.data?.results ?? r.data ?? []))
      .catch(() => {})
    setNewDept('')
  }, [newFac])

  async function saveNew() {
    setNewError('')
    if (!newName.trim() || !newCode.trim() || !newDept) {
      setNewError('Please fill in all required fields.'); return
    }
    setNewSaving(true)
    try {
      await api.post('/institutions/courses/', {
        course_name: newName.trim(),
        course_code: newCode.trim().toUpperCase(),
        department: newDept,
        semester: newSem,
      })
      setNewOpen(false)
      setNewName(''); setNewCode(''); setNewFac(''); setNewDept(''); setNewSem('Both')
      loadCourses()
    } catch (e) {
      setNewError(e?.response?.data?.detail ?? Object.values(e?.response?.data ?? {})?.[0]?.[0] ?? 'Failed to create course.')
    } finally {
      setNewSaving(false)
    }
  }

  function openEdit(c) {
    setEditCourse(c)
    setEditName(c.course_name)
    setEditCode(c.course_code)
    setEditSem(c.semester ?? 'Both')
    setEditOpen(true)
  }

  async function saveEdit() {
    if (!editCourse) return
    setEditSaving(true)
    try {
      await api.patch(`/institutions/courses/${editCourse.id}/`, {
        course_name: editName.trim(),
        course_code: editCode.trim().toUpperCase(),
        semester: editSem,
      })
      setEditOpen(false)
      loadCourses()
    } catch { alert('Failed to save changes.') }
    finally { setEditSaving(false) }
  }

  async function deleteCourse() {
    if (!editCourse || !confirm('Delete this course? This cannot be undone.')) return
    try {
      await api.delete(`/institutions/courses/${editCourse.id}/`)
      setEditOpen(false)
      loadCourses()
    } catch { alert('Failed to delete course.') }
  }

  return (
    <div>
      <div className="pg-head-row">
        <div className="pg-head">
          <div className="pg-title">Courses</div>
          <div className="pg-sub">All courses registered under your institution</div>
        </div>
        <button className="btn-primary" onClick={() => setNewOpen(true)}>
          <IcPlus /> New Course
        </button>
      </div>

      <div className="filter-bar">
        <select className="filter-sel" value={filterFac} onChange={e => setFilterFac(e.target.value)}>
          <option value="">All Faculties</option>
          {faculties.map(f => <option key={f.id} value={String(f.id)}>{f.name}</option>)}
        </select>
        <select className="filter-sel" value={filterDept} onChange={e => setFilterDept(e.target.value)} disabled={!filterFac}>
          <option value="">All Departments</option>
          {depts.map(d => <option key={d.id} value={String(d.id)}>{d.name}</option>)}
        </select>
      </div>

      <div className="tbl-wrap">
        <table className="exam-tbl">
          <colgroup>
            <col /><col style={{ width: 80 }} /><col style={{ width: 100 }} /><col style={{ width: 160 }} /><col style={{ width: 120 }} />
          </colgroup>
          <thead>
            <tr><th>Course Name</th><th>Code</th><th>Semester</th><th>Department</th><th></th></tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan="5" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>Loading...</td></tr>
            ) : courses.length === 0 ? (
              <tr><td colSpan="5" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>No courses found.</td></tr>
            ) : courses.map(c => (
              <tr key={c.id}>
                <td><div className="er-name">{c.course_name}</div></td>
                <td style={{ fontSize: 13 }}>{c.course_code}</td>
                <td style={{ fontSize: 13, color: 'var(--text-2)' }}>{c.semester_display ?? c.semester ?? 'Both'}</td>
                <td style={{ fontSize: 13, color: 'var(--text-2)' }}>{c.department_name ?? ''}</td>
                <td><button className="row-btn" onClick={() => openEdit(c)}>Edit</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* New Course Modal */}
      {newOpen && (
        <>
          <div className="modal-bg show" onClick={() => setNewOpen(false)} />
          <div className="modal-wrap open" onClick={() => setNewOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">New Course</div>
                <button className="modal-x" onClick={() => setNewOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div className="field-grp">
                  <label>Faculty</label>
                  <select className="field-inp" value={newFac} onChange={e => setNewFac(e.target.value)} style={{ appearance: 'auto' }}>
                    <option value="">Select faculty</option>
                    {faculties.map(f => <option key={f.id} value={String(f.id)}>{f.name}</option>)}
                  </select>
                </div>
                <div className="field-grp">
                  <label>Department</label>
                  <select className="field-inp" value={newDept} onChange={e => setNewDept(e.target.value)} disabled={!newFac} style={{ appearance: 'auto' }}>
                    <option value="">Select faculty first</option>
                    {newDepts.map(d => <option key={d.id} value={String(d.id)}>{d.name}</option>)}
                  </select>
                </div>
                <div className="field-grp">
                  <label>Course Name</label>
                  <input className="field-inp" type="text" placeholder="e.g. Introduction to Computing" value={newName} onChange={e => setNewName(e.target.value)} />
                </div>
                <div className="form-row">
                  <div className="field-grp">
                    <label>Course Code</label>
                    <input className="field-inp" type="text" placeholder="e.g. CSC101" value={newCode} onChange={e => setNewCode(e.target.value)} />
                  </div>
                  <div className="field-grp">
                    <label>Semester</label>
                    <select className="field-inp" value={newSem} onChange={e => setNewSem(e.target.value)} style={{ appearance: 'auto' }}>
                      <option value="First">First Semester</option>
                      <option value="Second">Second Semester</option>
                      <option value="Both">Both Semesters</option>
                    </select>
                  </div>
                </div>
                {newError && <div style={{ fontSize: 12.5, color: 'var(--er)', marginTop: 4 }}>{newError}</div>}
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setNewOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={newSaving} onClick={saveNew}>
                  {newSaving ? 'Creating...' : 'Create Course'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Edit Course Modal */}
      {editOpen && editCourse && (
        <>
          <div className="modal-bg show" onClick={() => setEditOpen(false)} />
          <div className="modal-wrap open" onClick={() => setEditOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Edit Course</div>
                <button className="modal-x" onClick={() => setEditOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div className="field-grp">
                  <label>Course Name</label>
                  <input className="field-inp" type="text" value={editName} onChange={e => setEditName(e.target.value)} />
                </div>
                <div className="form-row">
                  <div className="field-grp">
                    <label>Course Code</label>
                    <input className="field-inp" type="text" value={editCode} onChange={e => setEditCode(e.target.value)} />
                  </div>
                  <div className="field-grp">
                    <label>Semester</label>
                    <select className="field-inp" value={editSem} onChange={e => setEditSem(e.target.value)} style={{ appearance: 'auto' }}>
                      <option value="First">First Semester</option>
                      <option value="Second">Second Semester</option>
                      <option value="Both">Both Semesters</option>
                    </select>
                  </div>
                </div>
                <div style={{ borderTop: '1px solid var(--border)', marginTop: 14, paddingTop: 14 }}>
                  <button className="row-btn btn-danger" onClick={deleteCourse}>Delete course</button>
                </div>
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setEditOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={editSaving} onClick={saveEdit}>
                  {editSaving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
