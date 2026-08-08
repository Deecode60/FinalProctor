import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

const IcX = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>

const COLORS = ['#4A72FF','#10B981','#8B5CF6','#F59E0B','#EF4444','#6B7280']

function avatarColor(i) { return COLORS[i % COLORS.length] }

function initials(name = '') {
  return name.trim().split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase()
}

export default function AdminProctors({ sessionId }) {
  const [proctors,    setProctors]    = useState([])
  const [faculties,   setFaculties]   = useState([])
  const [depts,       setDepts]       = useState([])
  const [loading,     setLoading]     = useState(true)
  const [filterFac,   setFilterFac]   = useState('')
  const [filterDept,  setFilterDept]  = useState('')

  // Edit proctor modal
  const [editOpen,    setEditOpen]    = useState(false)
  const [editProctor, setEditProctor] = useState(null)
  const [editActive,  setEditActive]  = useState(true)
  const [editSaving,  setEditSaving]  = useState(false)

  const loadProctors = useCallback(() => {
    setLoading(true)
    const params = {}
    if (sessionId)  params.session_id  = sessionId
    if (filterFac)  params.faculty     = filterFac
    if (filterDept) params.department  = filterDept
    api.get('/accounts/admin/proctors/', { params })
      .then(r => setProctors(r.data?.results ?? r.data ?? []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [sessionId, filterFac, filterDept])

  useEffect(() => { loadProctors() }, [loadProctors])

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

  function openEdit(p) {
    setEditProctor(p)
    setEditActive(p.is_active)
    setEditOpen(true)
  }

  async function saveEdit() {
    if (!editProctor) return
    setEditSaving(true)
    try {
      await api.patch(`/accounts/users/${editProctor.id}/`, { is_active: editActive })
      setEditOpen(false)
      loadProctors()
    } catch { alert('Failed to update proctor status.') }
    finally { setEditSaving(false) }
  }

  async function removeProctor() {
    if (!editProctor || !confirm('Remove this proctor from the institution? They will lose access.')) return
    try {
      await api.delete(`/accounts/users/${editProctor.id}/`)
      setEditOpen(false)
      loadProctors()
    } catch { alert('Failed to remove proctor.') }
  }

  return (
    <div>
      <div className="pg-head">
        <div className="pg-title">Proctors</div>
        <div className="pg-sub">All proctors registered under your institution</div>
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
        <table className="exam-tbl" id="proctors-table">
          <thead>
            <tr>
              <th>Proctor</th>
              <th>Department</th>
              <th>Assigned</th>
              <th>Completed</th>
              <th>Open Flags</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan="7" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>Loading...</td></tr>
            ) : proctors.length === 0 ? (
              <tr><td colSpan="7" style={{ textAlign: 'center', padding: 32, color: 'var(--text-3)' }}>No proctors found.</td></tr>
            ) : proctors.map((p, i) => {
              const flagColor = (p.open_flags ?? 0) >= 15 ? 'var(--er)' : (p.open_flags ?? 0) >= 7 ? 'var(--wn)' : 'var(--text-2)'
              return (
                <tr key={p.id}>
                  <td>
                    <div className="pr-name-cell">
                      <div className="pr-av" style={{ background: p.avatar_url ? 'transparent' : avatarColor(i), overflow: 'hidden' }}>
                        {p.avatar_url
                          ? <img src={p.avatar_url} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                          : initials(p.name)
                        }
                      </div>
                      <div>
                        <div className="pr-nm">{p.name}</div>
                        <div className="pr-em">{p.faculty ?? ''}{p.faculty && p.email ? ' · ' : ''}{p.email ?? ''}</div>
                      </div>
                    </div>
                  </td>
                  <td>{p.department}</td>
                  <td>{p.assigned_exams ?? 0}</td>
                  <td>{p.completed_exams ?? 0}</td>
                  <td style={{ color: flagColor, fontWeight: 700 }}>{p.open_flags ?? 0}</td>
                  <td>
                    {p.is_active
                      ? <span className="chip chip-active">Active</span>
                      : <span className="chip chip-completed">Inactive</span>
                    }
                  </td>
                  <td>
                    <button className="row-btn" onClick={() => openEdit(p)}>Edit</button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Edit Proctor Modal */}
      {editOpen && editProctor && (
        <>
          <div className="modal-bg show" onClick={() => setEditOpen(false)} />
          <div className="modal-wrap open" onClick={() => setEditOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Edit Proctor</div>
                <button className="modal-x" onClick={() => setEditOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div style={{ display: 'flex', alignItems: 'center', gap: 14, padding: '12px 0', marginBottom: 6, borderBottom: '1px solid var(--border)' }}>
                  <div className="pr-av" style={{ width: 44, height: 44, fontSize: 16, background: '#4A72FF', flexShrink: 0 }}>
                    {initials(editProctor.name)}
                  </div>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--text)' }}>{editProctor.name}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-3)', marginTop: 2 }}>{editProctor.email}</div>
                    <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 1 }}>{editProctor.department}</div>
                  </div>
                </div>
                <div className="field-grp">
                  <label>Status</label>
                  <select className="field-inp" value={editActive ? 'active' : 'inactive'} onChange={e => setEditActive(e.target.value === 'active')} style={{ appearance: 'auto' }}>
                    <option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
                <div style={{ borderTop: '1px solid var(--border)', marginTop: 14, paddingTop: 14 }}>
                  <div style={{ fontSize: 12, color: 'var(--text-3)', marginBottom: 9 }}>Removing a proctor will revoke their access. This cannot be undone.</div>
                  <button className="row-btn btn-danger" onClick={removeProctor}>Remove proctor</button>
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
