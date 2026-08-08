import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

const IcPlus = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
const IcX    = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>

const IcBuilding = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M9 3H5a2 2 0 0 0-2 2v4m6-6h10a2 2 0 0 1 2 2v4M9 3v18m0 0h10a2 2 0 0 0 2-2V9M9 21H5a2 2 0 0 1-2-2V9m0 0h18"/></svg>

export default function AdminStructure() {
  const [faculties, setFaculties] = useState([])
  const [allDepts,  setAllDepts]  = useState({})
  const [loading,   setLoading]   = useState(true)
  const [openFacs,  setOpenFacs]  = useState({})

  // New faculty modal
  const [newFacOpen,   setNewFacOpen]   = useState(false)
  const [newFacName,   setNewFacName]   = useState('')
  const [newFacSaving, setNewFacSaving] = useState(false)
  const [newFacError,  setNewFacError]  = useState('')

  // New department modal
  const [newDeptOpen,   setNewDeptOpen]   = useState(false)
  const [newDeptFac,    setNewDeptFac]    = useState(null)
  const [newDeptName,   setNewDeptName]   = useState('')
  const [newDeptSaving, setNewDeptSaving] = useState(false)
  const [newDeptError,  setNewDeptError]  = useState('')

  // Edit modal
  const [editOpen,   setEditOpen]   = useState(false)
  const [editType,   setEditType]   = useState('')
  const [editItem,   setEditItem]   = useState(null)
  const [editName,   setEditName]   = useState('')
  const [editSaving, setEditSaving] = useState(false)

  const loadAll = useCallback(() => {
    setLoading(true)
    Promise.all([
      api.get('/institutions/faculties/'),
      api.get('/institutions/departments/'),
    ]).then(([facRes, deptRes]) => {
      const facs  = facRes.data?.results  ?? facRes.data  ?? []
      const depts = deptRes.data?.results ?? deptRes.data ?? []
      setFaculties(facs)
      const grouped = {}
      depts.forEach(d => {
        const key = d.faculty
        if (!grouped[key]) grouped[key] = []
        grouped[key].push(d)
      })
      setAllDepts(grouped)
    }).catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => { loadAll() }, [loadAll])

  function toggleFaculty(id) {
    setOpenFacs(o => ({ ...o, [id]: !o[id] }))
  }

  async function saveNewFac() {
    setNewFacError('')
    if (!newFacName.trim()) { setNewFacError('Faculty name is required.'); return }
    setNewFacSaving(true)
    try {
      await api.post('/institutions/faculties/', { name: newFacName.trim() })
      setNewFacOpen(false); setNewFacName('')
      loadAll()
    } catch (e) {
      setNewFacError(e?.response?.data?.detail ?? Object.values(e?.response?.data ?? {})?.[0]?.[0] ?? 'Failed to create faculty.')
    } finally { setNewFacSaving(false) }
  }

  function openNewDept(fac) {
    setNewDeptFac(fac); setNewDeptName(''); setNewDeptError('')
    setNewDeptOpen(true)
  }

  async function saveNewDept() {
    setNewDeptError('')
    if (!newDeptName.trim()) { setNewDeptError('Department name is required.'); return }
    setNewDeptSaving(true)
    try {
      await api.post('/institutions/departments/', { name: newDeptName.trim(), faculty: newDeptFac.id })
      setNewDeptOpen(false)
      loadAll()
    } catch (e) {
      setNewDeptError(e?.response?.data?.detail ?? Object.values(e?.response?.data ?? {})?.[0]?.[0] ?? 'Failed to create department.')
    } finally { setNewDeptSaving(false) }
  }

  function openEdit(type, item) {
    setEditType(type); setEditItem(item)
    setEditName(item.name)
    setEditOpen(true)
  }

  async function saveEdit() {
    if (!editItem) return
    setEditSaving(true)
    const url = editType === 'faculty'
      ? `/institutions/faculties/${editItem.id}/`
      : `/institutions/departments/${editItem.id}/`
    try {
      await api.patch(url, { name: editName.trim() })
      setEditOpen(false)
      loadAll()
    } catch { alert('Failed to save changes.') }
    finally { setEditSaving(false) }
  }

  async function deleteEdit() {
    if (!editItem || !confirm(`Delete this ${editType}? This cannot be undone.`)) return
    const url = editType === 'faculty'
      ? `/institutions/faculties/${editItem.id}/`
      : `/institutions/departments/${editItem.id}/`
    try {
      await api.delete(url)
      setEditOpen(false)
      loadAll()
    } catch { alert('Failed to delete.') }
  }

  return (
    <div>
      <div className="pg-head-row">
        <div className="pg-head">
          <div className="pg-title">Faculties &amp; Departments</div>
          <div className="pg-sub">Manage your institution's academic structure</div>
        </div>
        <button className="btn-primary" onClick={() => { setNewFacName(''); setNewFacError(''); setNewFacOpen(true) }}>
          <IcPlus /> Add Faculty
        </button>
      </div>

      {loading ? (
        <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-3)' }}>Loading...</div>
      ) : faculties.length === 0 ? (
        <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-3)', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 14 }}>
          No faculties yet. Add one to get started.
        </div>
      ) : (
        <div className="fac-list">
          {faculties.map(fac => {
            const isOpen = !!openFacs[fac.id]
            const depts  = allDepts[fac.id] ?? []
            const deptCount = depts.length
            return (
              <div key={fac.id} className={`fac-card${isOpen ? ' open' : ''}`}>
                <div className="fac-hd" onClick={() => toggleFaculty(fac.id)}>
                  <div className="fac-ic"><IcBuilding /></div>
                  <div className="fac-info">
                    <div className="fac-nm">{fac.name}</div>
                    <div className="fac-cnt">{deptCount} department{deptCount !== 1 ? 's' : ''}</div>
                  </div>
                  <div className="row-actions" onClick={e => e.stopPropagation()}>
                    <button className="row-btn" onClick={() => openEdit('faculty', fac)}>Edit</button>
                  </div>
                  <div className="fac-chev">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
                  </div>
                </div>
                <div className="fac-body">
                  <div className="fac-body-hd">
                    <span className="fac-body-lbl">Departments</span>
                    <button className="row-btn" onClick={() => openNewDept(fac)}>+ Add Department</button>
                  </div>
                  {deptCount === 0 ? (
                    <div className="dept-row" style={{ color: 'var(--text-3)', fontSize: 13, fontStyle: 'italic' }}>No departments yet.</div>
                  ) : depts.map(d => (
                    <div key={d.id} className="dept-row">
                      <div className="dept-nm">{d.name}</div>
                      <div className="row-actions">
                        <button className="row-btn" onClick={() => openEdit('department', d)}>Edit</button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* New Faculty Modal */}
      {newFacOpen && (
        <>
          <div className="modal-bg show" onClick={() => setNewFacOpen(false)} />
          <div className="modal-wrap open" onClick={() => setNewFacOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Add Faculty</div>
                <button className="modal-x" onClick={() => setNewFacOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div className="field-grp">
                  <label>Faculty Name</label>
                  <input className="field-inp" type="text" placeholder="e.g. Faculty of Science" value={newFacName} onChange={e => setNewFacName(e.target.value)} />
                </div>
                {newFacError && <div style={{ fontSize: 12.5, color: 'var(--er)' }}>{newFacError}</div>}
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setNewFacOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={newFacSaving} onClick={saveNewFac}>
                  {newFacSaving ? 'Creating...' : 'Add Faculty'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* New Department Modal */}
      {newDeptOpen && newDeptFac && (
        <>
          <div className="modal-bg show" onClick={() => setNewDeptOpen(false)} />
          <div className="modal-wrap open" onClick={() => setNewDeptOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Add Department</div>
                <button className="modal-x" onClick={() => setNewDeptOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div style={{ fontSize: 12.5, color: 'var(--text-3)', padding: '9px 12px', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 9 }}>
                  Faculty: <strong style={{ color: 'var(--text)' }}>{newDeptFac.name}</strong>
                </div>
                <div className="field-grp">
                  <label>Department Name</label>
                  <input className="field-inp" type="text" placeholder="e.g. Department of Computer Science" value={newDeptName} onChange={e => setNewDeptName(e.target.value)} />
                </div>
                {newDeptError && <div style={{ fontSize: 12.5, color: 'var(--er)' }}>{newDeptError}</div>}
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setNewDeptOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={newDeptSaving} onClick={saveNewDept}>
                  {newDeptSaving ? 'Creating...' : 'Add Department'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Edit Faculty / Department Modal */}
      {editOpen && editItem && (
        <>
          <div className="modal-bg show" onClick={() => setEditOpen(false)} />
          <div className="modal-wrap open" onClick={() => setEditOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">Edit {editType === 'faculty' ? 'Faculty' : 'Department'}</div>
                <button className="modal-x" onClick={() => setEditOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div className="field-grp">
                  <label>Name</label>
                  <input className="field-inp" type="text" value={editName} onChange={e => setEditName(e.target.value)} />
                </div>
                <div style={{ borderTop: '1px solid var(--border)', marginTop: 14, paddingTop: 14 }}>
                  <div style={{ fontSize: 12, color: 'var(--text-3)', marginBottom: 9 }}>
                    Deleting this {editType} will also remove all associated {editType === 'faculty' ? 'departments and ' : ''}courses.
                  </div>
                  <button className="row-btn btn-danger" onClick={deleteEdit}>Delete {editType}</button>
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
