import { useState, useEffect } from 'react'
import api from '../api/axios'

const IcX = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
const IcChev = ({ open }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
    style={{ width: 14, height: 14, flexShrink: 0, transition: 'transform .18s', transform: open ? 'rotate(90deg)' : 'rotate(0deg)', color: 'var(--text-3)' }}>
    <polyline points="9 18 15 12 9 6" />
  </svg>
)

function initials(name = '') {
  return name.trim().split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase()
}

export default function AdminSettings({ sessions, currentSessionId, onSessionChange, me, onEditProfile }) {
  const [openSessions,  setOpenSessions]  = useState({})
  const [settingCurr,   setSettingCurr]   = useState(null)
  const [institution,   setInstitution]   = useState(null)

  // New session modal
  const [newSessOpen,   setNewSessOpen]   = useState(false)
  const [newSessName,   setNewSessName]   = useState('')
  const [newSessSaving, setNewSessSaving] = useState(false)
  const [newSessError,  setNewSessError]  = useState('')

  useEffect(() => {
    if (!me?.institution) return
    api.get(`/accounts/institutions/${me.institution}/`)
      .then(r => setInstitution(r.data))
      .catch(() => {})
  }, [me?.institution])

  function toggleSession(id) {
    setOpenSessions(o => ({ ...o, [id]: !o[id] }))
  }

  async function setCurrentSession(id) {
    setSettingCurr(id)
    try {
      await api.post(`/institutions/academic-sessions/${id}/set-current/`)
      const updated = sessions.map(s => ({ ...s, is_current: s.id === id }))
      onSessionChange(updated)
    } catch { alert('Failed to set current session.') }
    finally { setSettingCurr(null) }
  }

  async function saveNewSession() {
    setNewSessError('')
    if (!newSessName.trim()) { setNewSessError('Session name is required.'); return }
    setNewSessSaving(true)
    try {
      await api.post('/institutions/academic-sessions/', { name: newSessName.trim() })
      setNewSessOpen(false); setNewSessName('')
      const r = await api.get('/institutions/academic-sessions/')
      onSessionChange(r.data?.results ?? r.data ?? [])
    } catch (e) {
      setNewSessError(e?.response?.data?.detail ?? Object.values(e?.response?.data ?? {})?.[0]?.[0] ?? 'Failed to create session.')
    } finally { setNewSessSaving(false) }
  }

  return (
    <div>
      <div className="pg-head">
        <div className="pg-title">Institution Settings</div>
        <div className="pg-sub">Manage sessions, institution profile, and admin account</div>
      </div>

      <div className="settings-grid">

        {/* ── Academic Sessions — full width row ── */}
        <div className="settings-card settings-full">
          <div className="settings-hd">
            <div className="settings-title">Academic Sessions</div>
            <button className="row-btn" onClick={() => { setNewSessName(''); setNewSessError(''); setNewSessOpen(true) }}>
              New Session
            </button>
          </div>
          <div className="settings-body" style={{ padding: '6px 20px 10px' }}>
            <p style={{ fontSize: 12.5, color: 'var(--text-2)', margin: 0 }}>
              Click a session to expand its details. Use <strong>Set as Current</strong> to make a session the active context for the entire dashboard.
            </p>
          </div>

          {sessions.length === 0 ? (
            <div style={{ padding: '28px 20px', textAlign: 'center', color: 'var(--text-3)', fontSize: 13 }}>
              No academic sessions yet. Create one to get started.
            </div>
          ) : sessions.map(s => {
            const isOpen  = !!openSessions[s.id]
            const isCurr  = s.is_current
            const loading = settingCurr === s.id
            return (
              <div key={s.id}>
                <div className="sess-row" onClick={() => toggleSession(s.id)}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)', lineHeight: 1.2 }}>{s.name}</div>
                    <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 3 }}>
                      {s.total_exams ?? 0} exams
                    </div>
                  </div>
                  {isCurr && <span className="sess-current-tag">Current</span>}
                  {!isCurr && (
                    <button
                      className="set-current-btn"
                      disabled={loading}
                      onClick={e => { e.stopPropagation(); setCurrentSession(s.id) }}
                    >
                      {loading ? 'Setting...' : 'Set as current'}
                    </button>
                  )}
                  <IcChev open={isOpen} />
                </div>

                {isOpen && (
                  <div className="sess-detail open">
                    <div className="sess-stat-row">
                      <div className="sess-stat">
                        <div className="sess-stat-val">{s.total_exams ?? 0}</div>
                        <div className="sess-stat-lbl">Total Exams</div>
                      </div>
                      <div className="sess-stat">
                        <div className="sess-stat-val">{s.total_proctors ?? 0}</div>
                        <div className="sess-stat-lbl">Proctors</div>
                      </div>
                      <div className="sess-stat">
                        <div className="sess-stat-val">{s.first_sem_exams ?? 0}</div>
                        <div className="sess-stat-lbl">First Sem</div>
                      </div>
                      <div className="sess-stat">
                        <div className="sess-stat-val">{s.second_sem_exams ?? 0}</div>
                        <div className="sess-stat-lbl">Second Sem</div>
                      </div>
                      <div className="sess-stat">
                        <div className="sess-stat-val">{s.live_exams ?? 0}</div>
                        <div className="sess-stat-lbl">Live Now</div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {/* ── Institution Profile ── */}
        <div className="settings-card">
          <div className="settings-hd">
            <div className="settings-title">Institution Profile</div>
          </div>
          <div className="settings-body">
            <div className="settings-row">
              <div className="settings-lbl">Institution Name</div>
              <div className="settings-val">{institution?.name ?? <span style={{ color: 'var(--text-3)' }}>Loading...</span>}</div>
            </div>
            <div className="settings-row">
              <div className="settings-lbl">Email Domain</div>
              <div className="settings-val">{institution?.email_domain ?? '-'}</div>
            </div>
            <div className="settings-row">
              <div className="settings-lbl">Status</div>
              <div className="settings-val">
                {institution != null
                  ? institution.is_active
                    ? <span className="status-badge ok"><span className="status-badge-dot" />Active</span>
                    : <span className="status-badge"><span className="status-badge-dot" />Inactive</span>
                  : '-'
                }
              </div>
            </div>
            <div className="settings-row">
              <div className="settings-lbl">Registered Since</div>
              <div className="settings-val">
                {institution?.created_at
                  ? new Date(institution.created_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })
                  : '-'
                }
              </div>
            </div>
          </div>
          <div style={{ margin: '0 20px 16px', padding: '10px 14px', background: 'var(--accent-dim)', borderRadius: 9, fontSize: 12.5, color: 'var(--text-2)', lineHeight: 1.55 }}>
            To update institution name or domain, contact <strong style={{ color: 'var(--accent)' }}>support@finalproctor.com</strong>
          </div>
        </div>

        {/* ── Right column: Admin Account + Integration stacked ── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>

          {/* Admin Account */}
          <div className="settings-card">
            <div className="settings-hd">
              <div className="settings-title">Admin Account</div>
              <button className="row-btn" onClick={onEditProfile}>Edit Profile</button>
            </div>

            {/* Avatar row */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 13, padding: '14px 20px', borderBottom: '1px solid var(--border)' }}>
              <div style={{ width: 52, height: 52, borderRadius: '50%', background: 'var(--accent)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: 15, flexShrink: 0, overflow: 'hidden' }}>
                {me?.avatar_url
                  ? <img src={me.avatar_url} style={{ width: '100%', height: '100%', objectFit: 'cover' }} alt="" />
                  : initials(me?.name ?? '')
                }
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--text)', lineHeight: 1.2 }}>{me?.name ?? '-'}</div>
                <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 2 }}>Institution Admin</div>
              </div>
            </div>

            <div className="settings-body">
              <div className="settings-row">
                <div className="settings-lbl">Name</div>
                <div className="settings-val">{me?.name ?? '-'}</div>
              </div>
              <div className="settings-row">
                <div className="settings-lbl">Email</div>
                <div className="settings-val" style={{ fontSize: 13, wordBreak: 'break-all' }}>{me?.email ?? '-'}</div>
              </div>
              <div className="settings-row">
                <div className="settings-lbl">Role</div>
                <div className="settings-val">Institution Admin</div>
              </div>
            </div>
          </div>

          {/* Integration */}
          <div className="settings-card">
            <div className="settings-hd">
              <div className="settings-title">Integration</div>
            </div>
            <div className="settings-body">
              <div className="settings-row">
                <div className="settings-lbl">API Key</div>
                <div className="settings-val" style={{ fontFamily: 'monospace', fontSize: 12 }}>
                  {institution?.api_key
                    ? '•'.repeat(Math.min((institution.api_key.length - 4), 12)) + institution.api_key.slice(-4)
                    : '-'
                  }
                </div>
              </div>
              <div className="settings-row">
                <div className="settings-lbl">Webhook Secret</div>
                <div className="settings-val" style={{ fontFamily: 'monospace', fontSize: 12 }}>—</div>
              </div>
            </div>
            <div style={{ padding: '10px 20px', fontSize: 12, color: 'var(--text-3)', borderTop: '1px solid var(--border)', lineHeight: 1.55 }}>
              For webhook or API integration, contact FinalProctor support.
            </div>
          </div>
        </div>

      </div>

      {/* New Session Modal */}
      {newSessOpen && (
        <>
          <div className="modal-bg show" onClick={() => setNewSessOpen(false)} />
          <div className="modal-wrap open" onClick={() => setNewSessOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-hd">
                <div className="modal-title">New Academic Session</div>
                <button className="modal-x" onClick={() => setNewSessOpen(false)}><IcX /></button>
              </div>
              <div className="modal-body">
                <div className="field-grp">
                  <label>Session Name</label>
                  <input
                    className="field-inp" type="text"
                    placeholder="e.g. 2024/2025 Academic Year"
                    value={newSessName} onChange={e => setNewSessName(e.target.value)}
                  />
                </div>
                {newSessError && <div style={{ fontSize: 12.5, color: 'var(--er)', marginTop: -4 }}>{newSessError}</div>}
              </div>
              <div className="modal-ft">
                <button className="btn-cancel" onClick={() => setNewSessOpen(false)}>Cancel</button>
                <button className="btn-save" style={{ flex: 1.5 }} disabled={newSessSaving} onClick={saveNewSession}>
                  {newSessSaving ? 'Creating...' : 'Create Session'}
                </button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
