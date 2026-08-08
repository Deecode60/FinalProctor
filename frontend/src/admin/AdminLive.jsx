import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

const IcX       = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
const IcRefresh = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
const IcShield  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>

function elapsed(startedAt) {
  if (!startedAt) return ''
  const diff = Math.floor((Date.now() - new Date(startedAt)) / 1000)
  if (diff < 60)  return `${diff}s`
  if (diff < 3600) return `${Math.floor(diff / 60)}m`
  return `${Math.floor(diff / 3600)}h ${Math.floor((diff % 3600) / 60)}m`
}

function riskChip(risk) {
  const map = { high: 'chip-high', medium: 'chip-med', low: 'chip-active' }
  return <span className={`chip ${map[risk] ?? 'chip-completed'}`}>{risk ?? 'low'}</span>
}

export default function AdminLive() {
  const [sessions,      setSessions]      = useState([])
  const [loading,       setLoading]       = useState(true)
  const [terminating,   setTerminating]   = useState(null)
  const [clearingStale, setClearingStale] = useState(false)
  const [tick,          setTick]          = useState(0)

  const load = useCallback(() => {
    setLoading(true)
    api.get('/sessions/', { params: { status: 'active' } })
      .then(r => setSessions(r.data?.results ?? r.data ?? []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => { load() }, [load])

  // Re-render elapsed timers every 30 s
  useEffect(() => {
    const id = setInterval(() => setTick(t => t + 1), 30000)
    return () => clearInterval(id)
  }, [])

  function terminate(session) {
    if (!window.confirm(`Terminate proctoring for ${session.lms_student_name}?`)) return
    setTerminating(session.id)
    api.post(`/sessions/${session.id}/terminate/`)
      .then(() => setSessions(prev => prev.filter(s => s.id !== session.id)))
      .catch(() => alert('Could not terminate session. Try again.'))
      .finally(() => setTerminating(null))
  }

  // Terminate all sessions that have been active for more than 24 hours.
  function clearStale() {
    const stale = sessions.filter(s => {
      const diffH = (Date.now() - new Date(s.started_at)) / 3600000
      return diffH > 24
    })
    if (stale.length === 0) { alert('No sessions older than 24 hours found.'); return }
    if (!window.confirm(`Terminate ${stale.length} stale session(s) older than 24 hours?`)) return
    setClearingStale(true)
    Promise.allSettled(stale.map(s => api.post(`/sessions/${s.id}/terminate/`)))
      .then(() => load())
      .finally(() => setClearingStale(false))
  }

  return (
    <div>
      <div className="pg-head">
        <div>
          <div className="pg-title">Live Sessions</div>
          <div className="pg-sub">All active proctoring sessions right now</div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button
            className="row-btn"
            onClick={clearStale}
            disabled={clearingStale || loading}
            style={{ color: 'var(--er)', borderColor: 'var(--er)' }}
          >
            {clearingStale ? 'Clearing...' : 'Clear Stale (24h+)'}
          </button>
          <button
            className="row-btn"
            onClick={load}
            disabled={loading}
            style={{ display: 'flex', alignItems: 'center', gap: 6 }}
          >
            <IcRefresh />
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      {/* Live banner */}
      <div className="live-banner">
        <div className="live-dot" />
        <div className="lb-body">
          <div className="lb-title">
            {loading
              ? 'Loading...'
              : `${sessions.length} student${sessions.length !== 1 ? 's' : ''} currently being proctored`}
          </div>
          <div className="lb-desc">Sessions are created automatically when students launch FinalProctor from Moodle</div>
        </div>
      </div>

      {loading ? (
        <div className="live-cards">
          {[0, 1, 2].map(i => (
            <div key={i} className="live-card" style={{ opacity: 0.4 }}>
              <div className="skel-val skel" style={{ width: '55%', marginBottom: 12 }} />
              <div className="skel-line skel" style={{ width: '35%' }} />
            </div>
          ))}
        </div>
      ) : sessions.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-3)' }}>
          <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--text)', marginBottom: 6 }}>No active sessions</div>
          <div style={{ fontSize: 13 }}>Sessions appear here when students open FinalProctor from Moodle.</div>
        </div>
      ) : (
        <div className="live-cards">
          {sessions.map(s => (
            <div key={s.id} className="live-card">
              <div className="lc-top">
                <div>
                  <div className="lc-nm">{s.lms_student_name}</div>
                  <div className="lc-course">{s.lms_exam_name || 'Unknown exam'}</div>
                </div>
                <span className="chip chip-active">Live</span>
              </div>
              <div className="lc-stats">
                <div className="lc-stat">
                  <div className="lc-stat-val">{elapsed(s.started_at)}</div>
                  <div className="lc-stat-lbl">Duration</div>
                </div>
                <div className="lc-stat">
                  <div className="lc-stat-val" style={s.total_flags > 0 ? { color: 'var(--wn)' } : {}}>
                    {s.total_flags ?? 0}
                  </div>
                  <div className="lc-stat-lbl">Flags</div>
                </div>
                <div className="lc-stat">
                  <div className="lc-stat-val">{s.confirmed_flags ?? 0}</div>
                  <div className="lc-stat-lbl">Confirmed</div>
                </div>
                <div className="lc-stat">
                  <div className="lc-stat-val">{riskChip(s.risk_score)}</div>
                  <div className="lc-stat-lbl">Risk</div>
                </div>
              </div>
              <div className="lc-foot">
                <div className="lc-proctors" style={{ fontSize: 12, color: 'var(--text-3)' }}>
                  <IcShield style={{ width: 13, height: 13, verticalAlign: 'middle', marginRight: 4 }} />
                  LTI session &middot; ID: {String(s.id).slice(0, 8)}...
                </div>
                <button
                  className="row-btn"
                  style={{ background: 'var(--er)', color: '#fff', opacity: terminating === s.id ? 0.6 : 1 }}
                  disabled={terminating === s.id}
                  onClick={() => terminate(s)}
                >
                  {terminating === s.id ? 'Stopping...' : 'Terminate'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
