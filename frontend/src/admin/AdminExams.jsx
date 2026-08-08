import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

function fmtDate(d) {
  if (!d) return ''
  const dt = new Date(d + 'T00:00:00')
  return dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}
function fmtTime(t) {
  if (!t) return ''
  const [h, m] = t.split(':')
  const hr = parseInt(h, 10)
  return `${hr % 12 || 12}:${m} ${hr < 12 ? 'AM' : 'PM'}`
}
function fmtDuration(mins) {
  if (!mins) return ''
  const h = Math.floor(mins / 60)
  const m = mins % 60
  if (h > 0 && m > 0) return `${h}h ${m}m`
  if (h > 0) return `${h}h`
  return `${m}m`
}

const DURATION_OPTIONS = [
  { value: 30,  label: '30 minutes' },
  { value: 45,  label: '45 minutes' },
  { value: 60,  label: '1 hour' },
  { value: 90,  label: '1 hour 30 min' },
  { value: 120, label: '2 hours' },
  { value: 150, label: '2 hours 30 min' },
  { value: 180, label: '3 hours' },
  { value: 240, label: '4 hours' },
]

function statusChip(s) {
  if (s === 'active')   return <span className="chip chip-active">Live</span>
  if (s === 'upcoming') return <span className="chip chip-upcoming">Upcoming</span>
  return <span className="chip chip-completed">Completed</span>
}

const IcPlus  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
const IcX     = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
const IcCheck = () => <svg viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
const IcCopy  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
const IcDone  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>

export default function AdminExams({ sessionId, sessionName, onGoToSettings }) {
  const [exams,      setExams]      = useState([])
  const [faculties,  setFaculties]  = useState([])
  const [depts,      setDepts]      = useState([])
  const [courses,    setCourses]    = useState([])
  const [proctors,   setProctors]   = useState([])
  const [loading,    setLoading]    = useState(true)
  const [filterFac,  setFilterFac]  = useState('')
  const [filterDept, setFilterDept] = useState('')
  const [filterSem,  setFilterSem]  = useState('')
  const [filterSt,   setFilterSt]   = useState('')

  // Assign modal
  const [assignOpen,    setAssignOpen]    = useState(false)
  const [assignExam,    setAssignExam]    = useState(null)
  const [assignSelected,setAssignSelected]= useState([])
  const [assignSaving,  setAssignSaving]  = useState(false)

  // New exam modal
  const [newOpen,    setNewOpen]    = useState(false)
  const [newFac,     setNewFac]     = useState('')
  const [newDept,    setNewDept]    = useState('')
  const [newSem,     setNewSem]     = useState('')
  const [newCourse,  setNewCourse]  = useState('')
  const [newDate,     setNewDate]     = useState('')
  const [newTime,     setNewTime]     = useState('09:00')
  const [newDuration, setNewDuration] = useState(120)
  const [newSaving,   setNewSaving]   = useState(false)
  const [newError,    setNewError]    = useState('')

  const [copiedId,   setCopiedId]   = useState(null)

  function copyCode(exam) {
    navigator.clipboard.writeText(exam.exam_code).then(() => {
      setCopiedId(exam.id)
      setTimeout(() => setCopiedId(null), 2000)
    })
  }

  // New exam — optional LMS activity ID
  const [newLmsId, setNewLmsId] = useState('')

  // Edit exam modal
  const [editOpen,   setEditOpen]   = useState(false)
  const [editExam,   setEditExam]   = useState(null)
  const [editDate,     setEditDate]     = useState('')
  const [editTime,     setEditTime]     = useState('')
  const [editDuration, setEditDuration] = useState(120)
  const [editLmsId,    setEditLmsId]    = useState('')
  const [editSaving,   setEditSaving]   = useState(false)

  const filteredDepts   = depts.filter(d => !filterFac  || d.faculty_id === filterFac  || d.faculty?.id === filterFac)
  const filteredCourses = courses.filter(c => {
    const depId = c.department?.id ?? c.department
    const facId = c.department?.faculty?.id ?? c.faculty_id
    if (filterFac  && facId  !== filterFac)  return false
    if (filterDept && String(depId) !== filterDept) return false
    return true
  })

  const loadExams = useCallback(() => {
    if (!sessionId) { setExams([]); setLoading(false); return }
    setLoading(true)
    const params = { session_id: sessionId }
    if (filterFac)  params.faculty    = filterFac
    if (filterDept) params.department = filterDept
    if (filterSem)  params.semester   = filterSem
    if (filterSt)   params.status     = filterSt
    api.get('/exams/', { params })
      .then(r => setExams(r.data?.results ?? r.data ?? []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [sessionId, filterFac, filterDept, filterSem, filterSt])

  useEffect(() => { loadExams() }, [loadExams])

  useEffect(() => {
    api.get('/institutions/faculties/')
      .then(r => setFaculties(r.data?.results ?? r.data ?? []))
      .catch(() => {})
    api.get('/accounts/admin/proctors/', { params: sessionId ? { session_id: sessionId } : {} })
      .then(r => setProctors(r.data?.results ?? r.data ?? []))
      .catch(() => {})
  }, [sessionId])

  useEffect(() => {
    if (!filterFac) { setDepts([]); setFilterDept(''); return }
    api.get('/institutions/departments/', { params: { faculty: filterFac } })
      .then(r => setDepts(r.data?.results ?? r.data ?? []))
      .catch(() => {})
    setFilterDept('')
  }, [filterFac])

  // New exam cascades
  const newDepts   = depts.length > 0 ? depts : []
  const newDeptAll = newFac ? faculties.find(f => String(f.id) === newFac) : null

  useEffect(() => {
    if (!newFac) { setNewDept(''); return }
    api.get('/institutions/departments/', { params: { faculty: newFac } })
      .then(r => setDepts(r.data?.results ?? r.data ?? []))
      .catch(() => {})
    setNewDept('')
  }, [newFac])

  useEffect(() => {
    if (!newDept || !newSem) { setCourses([]); setNewCourse(''); return }
    const params = { department: newDept }
    if (newSem !== 'Both') params.semester = newSem
    api.get('/institutions/courses/', { params })
      .then(r => { setCourses(r.data?.results ?? r.data ?? []); setNewCourse('') })
      .catch(() => {})
  }, [newDept, newSem])

  function openAssign(exam) {
    const currentIds = (exam.assigned_proctors ?? []).map(ep => String(ep.proctor))
    setAssignExam(exam)
    setAssignSelected(currentIds)
    setAssignOpen(true)
  }

  function toggleProctor(id) {
    const sid = String(id)
    setAssignSelected(prev => prev.includes(sid) ? prev.filter(x => x !== sid) : [...prev, sid])
  }

  async function saveAssign() {
    if (!assignExam) return
    setAssignSaving(true)
    try {
      await api.post(`/exams/${assignExam.id}/bulk-assign-proctors/`, { proctor_ids: assignSelected })
      setAssignOpen(false)
      loadExams()
    } catch (e) {
      alert(e?.response?.data?.proctor_ids?.[0] ?? 'Failed to save assignment.')
    } finally {
      setAssignSaving(false)
    }
  }

  function openEdit(exam) {
    setEditExam(exam)
    setEditDate(exam.scheduled_date ?? '')
    setEditTime(exam.scheduled_time?.slice(0,5) ?? '')
    setEditDuration(exam.duration_minutes ?? 120)
    setEditLmsId(exam.lms_exam_id ?? '')
    setEditOpen(true)
  }

  async function saveEdit() {
    if (!editExam) return
    setEditSaving(true)
    try {
      await api.patch(`/exams/${editExam.id}/`, {
        scheduled_date: editDate,
        scheduled_time: editTime,
        duration_minutes: parseInt(editDuration),
        lms_exam_id: editLmsId.trim() || null,
      })
      setEditOpen(false)
      loadExams()
    } catch {
      alert('Failed to save changes.')
    } finally {
      setEditSaving(false)
    }
  }

  async function deleteEditExam() {
    if (!editExam || !confirm('Delete this exam? This action cannot be undone.')) return
    try {
      await api.delete(`/exams/${editExam.id}/`)
      setEditOpen(false)
      loadExams()
    } catch { alert('Failed to delete exam.') }
  }

  async function saveNew() {
    setNewError('')
    if (!newCourse || !newDate || !newTime) { setNewError('Please fill in all fields.'); return }
    if (!sessionId) { setNewError('No active session.'); return }
    setNewSaving(true)
    const sel = courses.find(c => String(c.id) === newCourse)
    try {
      await api.post('/exams/', {
        exam_name: sel?.course_name ?? '',
        course: newCourse,
        academic_session: sessionId,
        semester: newSem,
        scheduled_date: newDate,
        scheduled_time: newTime,
        duration_minutes: parseInt(newDuration),
        lms_exam_id: newLmsId.trim() || null,
      })
      setNewOpen(false)
      setNewFac(''); setNewDept(''); setNewSem(''); setNewCourse(''); setNewDate(''); setNewTime('09:00'); setNewDuration(120); setNewLmsId('')
      loadExams()
    } catch (e) {
      setNewError(e?.response?.data?.detail ?? Object.values(e?.response?.data ?? {})?.[0]?.[0] ?? 'Failed to create exam.')
    } finally {
      setNewSaving(false)
    }
  }

  return (
    <div>
      <div className="pg-head-row">
        <div className="pg-head">
          <div className="pg-title">Exams</div>
          <div className="pg-sub">Manage and schedule all institution exams</div>
        </div>
        <button className="btn-primary" onClick={() => setNewOpen(true)}>
          <IcPlus /> New Exam
        </button>
      </div>

      {sessionName && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '.06em', textTransform: 'uppercase', color: 'var(--text-3)' }}>Session</span>
          <span style={{ fontSize: 13, fontWeight: 700, color: 'var(--text)' }}>{sessionName}</span>
          {onGoToSettings && (
            <button onClick={onGoToSettings} style={{ marginLeft: 'auto', fontSize: 11.5, color: 'var(--accent)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit', fontWeight: 500, padding: 0 }}>
              Change in Settings &rsaquo;
            </button>
          )}
        </div>
      )}

      <div className="filter-bar">
        <select className="filter-sel" value={filterFac} onChange={e => setFilterFac(e.target.value)}>
          <option value="">All Faculties</option>
          {faculties.map(f => <option key={f.id} value={String(f.id)}>{f.name}</option>)}
        </select>
        <select className="filter-sel" value={filterDept} onChange={e => setFilterDept(e.target.value)} disabled={!filterFac}>
          <option value="">All Departments</option>
          {depts.map(d => <option key={d.id} value={String(d.id)}>{d.name}</option>)}
        </select>
        <select className="filter-sel" value={filterSem} onChange={e => setFilterSem(e.target.value)}>
          <option value="">All Semesters</option>
          <option value="first">First Semester</option>
          <option value="second">Second Semester</option>
        </select>
        <select className="filter-sel" value={filterSt} onChange={e => setFilterSt(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="active">Live</option>
          <option value="upcoming">Upcoming</option>
          <option value="completed">Completed</option>
        </select>
      </div>

      <div className="tbl-wrap">
        <table className="exam-tbl" id="exams-table">
          <thead>
            <tr>
              <th>Exam</th><th>Date</th><th>Time</th><th>Duration</th><th>Proctors</th><th>Status</th><th></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan="6" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>Loading...</td></tr>
            ) : exams.length === 0 ? (
              <tr><td colSpan="6" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>No exams found for this session.</td></tr>
            ) : exams.map(ex => {
              const proctorCount = ex.assigned_proctors?.length ?? 0
              return (
                <tr key={ex.id}>
                  <td>
                    <div className="er-name">{ex.exam_name}</div>
                    <div className="er-course">{ex.course_code} &middot; {ex.semester_display}</div>
                    <div className="er-code-row">
                      <span className="er-code">{ex.exam_code}</span>
                      <button className="er-copy-btn" onClick={() => copyCode(ex)} title="Copy exam code">
                        {copiedId === ex.id ? <IcDone /> : <IcCopy />}
                      </button>
                      {copiedId === ex.id && <span className="er-copied">Copied!</span>}
                    </div>
                  </td>
                  <td>{fmtDate(ex.scheduled_date)}</td>
                  <td>{fmtTime(ex.scheduled_time)}</td>
                  <td style={{ fontVariantNumeric: 'tabular-nums', color: 'var(--text-2)', fontSize: 13 }}>{fmtDuration(ex.duration_minutes)}</td>
                  <td>
                    {proctorCount === 0
                      ? <span className="chip chip-er">Unassigned</span>
                      : <span className={`chip chip-${ex.status === 'active' ? 'active' : ex.status === 'upcoming' ? 'upcoming' : 'completed'}`}>{proctorCount} assigned</span>
                    }
                  </td>
                  <td>{statusChip(ex.status)}</td>
                  <td>
                    <div className="row-actions">
                      {ex.status !== 'completed' && (
                        <button className="row-btn" onClick={() => openAssign(ex)}>Assign</button>
                      )}
                      <button className="row-btn" onClick={() => openEdit(ex)}>Edit</button>
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Assign Proctors Modal */}
      {assignOpen && (
        <>
          <div className="modal-bg show" onClick={() => setAssignOpen(false)} />
          <div className="modal-wrap open" onClick={() => setAssignOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Assign Proctors</div>
                <button className="modal-x" onClick={() => setAssignOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <p style={{ fontSize: 13, color: 'var(--text-2)', margin: 0 }}>{assignExam?.exam_name}</p>
                <p style={{ fontSize: 12.5, color: 'var(--text-3)', margin: '4px 0 10px' }}>Select one or more proctors.</p>
                <div className="proctor-list">
                  {proctors.length === 0 && (
                    <div style={{ padding: '14px 16px', color: 'var(--text-3)', fontSize: 13 }}>No proctors registered in your institution.</div>
                  )}
                  {proctors.map(p => {
                    const sid = String(p.id)
                    const sel = assignSelected.includes(sid)
                    return (
                      <div key={p.id} className={`proctor-item${sel ? ' selected' : ''}`} onClick={() => toggleProctor(p.id)}>
                        <div className="pi-av" style={{ background: '#4A72FF' }}>{(p.name || '').split(' ').slice(0,2).map(w=>w[0]).join('').toUpperCase()}</div>
                        <div className="pi-info">
                          <div className="pi-nm">{p.name}</div>
                          <div className="pi-dept">{p.department} &middot; {p.assigned_exams ?? 0} exams</div>
                        </div>
                        <div className="pi-check">{sel && <IcCheck />}</div>
                      </div>
                    )
                  })}
                </div>
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setAssignOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={assignSaving} onClick={saveAssign}>
                  {assignSaving ? 'Saving...' : 'Save Assignment'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* New Exam Modal */}
      {newOpen && (
        <>
          <div className="modal-bg show" onClick={() => setNewOpen(false)} />
          <div className="modal-wrap open" onClick={() => setNewOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">New Exam</div>
                <button className="modal-x" onClick={() => setNewOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                {sessionName && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '9px 12px', background: 'var(--accent-dim)', border: '1px solid var(--border-f)', borderRadius: 9, marginBottom: 4 }}>
                    <span style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--ok)', flexShrink: 0, display: 'inline-block' }} />
                    <span style={{ fontSize: 12, color: 'var(--text-2)' }}>Session: <strong style={{ color: 'var(--text)' }}>{sessionName}</strong></span>
                  </div>
                )}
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
                    {depts.map(d => <option key={d.id} value={String(d.id)}>{d.name}</option>)}
                  </select>
                </div>
                <div className="field-grp">
                  <label>Semester</label>
                  <select className="field-inp" value={newSem} onChange={e => setNewSem(e.target.value)} disabled={!newDept} style={{ appearance: 'auto' }}>
                    <option value="">Select department first</option>
                    <option value="first">First Semester</option>
                    <option value="second">Second Semester</option>
                  </select>
                </div>
                <div className="field-grp">
                  <label>Course</label>
                  <select className="field-inp" value={newCourse} onChange={e => setNewCourse(e.target.value)} disabled={!newSem || courses.length === 0} style={{ appearance: 'auto' }}>
                    <option value="">Select semester first</option>
                    {courses.map(c => <option key={c.id} value={String(c.id)}>{c.course_name} ({c.course_code})</option>)}
                  </select>
                </div>
                <div className="form-row">
                  <div className="field-grp">
                    <label>Exam Date</label>
                    <input className="field-inp" type="date" value={newDate} onChange={e => setNewDate(e.target.value)} />
                  </div>
                  <div className="field-grp">
                    <label>Start Time</label>
                    <input className="field-inp" type="time" value={newTime} onChange={e => setNewTime(e.target.value)} />
                  </div>
                </div>
                <div className="field-grp">
                  <label>Duration</label>
                  <select className="field-inp" value={newDuration} onChange={e => setNewDuration(e.target.value)} style={{ appearance: 'auto' }}>
                    {DURATION_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </div>
                <div className="field-grp">
                  <label>LMS Activity ID <span style={{ fontWeight: 400, color: 'var(--text-3)' }}>(optional)</span></label>
                  <input className="field-inp" type="text" placeholder="Moodle resource_link_id" value={newLmsId} onChange={e => setNewLmsId(e.target.value)} />
                  <span style={{ fontSize: 11.5, color: 'var(--text-3)', marginTop: 3, display: 'block' }}>Links LTI sessions from this Moodle activity. Leave blank to match by exam name.</span>
                </div>
                {newError && <div style={{ fontSize: 12.5, color: 'var(--er)', marginTop: 4 }}>{newError}</div>}
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setNewOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={newSaving} onClick={saveNew}>
                  {newSaving ? 'Creating...' : 'Create Exam'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Edit Exam Modal */}
      {editOpen && editExam && (
        <>
          <div className="modal-bg show" onClick={() => setEditOpen(false)} />
          <div className="modal-wrap open" onClick={() => setEditOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Edit Exam</div>
                <button className="modal-x" onClick={() => setEditOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div style={{ background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 9, padding: 12, marginBottom: 4 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text)' }}>{editExam.exam_name}</div>
                  <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 3 }}>{editExam.course_code}</div>
                </div>
                <div className="form-row">
                  <div className="field-grp">
                    <label>Exam Date</label>
                    <input className="field-inp" type="date" value={editDate} onChange={e => setEditDate(e.target.value)} />
                  </div>
                  <div className="field-grp">
                    <label>Start Time</label>
                    <input className="field-inp" type="time" value={editTime} onChange={e => setEditTime(e.target.value)} />
                  </div>
                </div>
                <div className="field-grp">
                  <label>Duration</label>
                  <select className="field-inp" value={editDuration} onChange={e => setEditDuration(e.target.value)} style={{ appearance: 'auto' }}>
                    {DURATION_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </div>
                <div className="field-grp">
                  <label>LMS Activity ID <span style={{ fontWeight: 400, color: 'var(--text-3)' }}>(optional)</span></label>
                  <input className="field-inp" type="text" placeholder="Moodle resource_link_id" value={editLmsId} onChange={e => setEditLmsId(e.target.value)} />
                  <span style={{ fontSize: 11.5, color: 'var(--text-3)', marginTop: 3, display: 'block' }}>Links LTI sessions from this Moodle activity. Leave blank to match by exam name.</span>
                </div>
                <div style={{ borderTop: '1px solid var(--border)', marginTop: 14, paddingTop: 14 }}>
                  <div style={{ fontSize: 12, color: 'var(--text-3)', marginBottom: 9 }}>Deleting this exam will remove all proctor assignments and flag history for it.</div>
                  <button className="row-btn btn-danger" onClick={deleteEditExam}>Delete exam</button>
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
