import { useState, useEffect } from 'react'
import api from '../api/axios'

/* ── Icons ─────────────────────────────────────────────────────────────── */
const IcClipboard = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>
    <rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>
  </svg>
)
const IcActivity = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>
  </svg>
)
const IcFlag = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
    <line x1="12" y1="9" x2="12" y2="13"/>
    <line x1="12" y1="17" x2="12.01" y2="17"/>
  </svg>
)
const IcCheck = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="20 6 9 17 4 12"/>
  </svg>
)
const IcCal = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2"/>
    <path d="M16 2v4M8 2v4M3 10h18"/>
  </svg>
)

/* ── Helpers ────────────────────────────────────────────────────────────── */
function fmtTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function fmtDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

function severityFromScore(score) {
  if (score == null) return 'low'
  if (score >= 0.9)  return 'high'
  if (score >= 0.75) return 'medium'
  return 'low'
}

/* ── Stat card ──────────────────────────────────────────────────────────── */
function StatCard({ icon, label, value, accent, loading }) {
  return (
    <div className={`stat-card accent-${accent}`}>
      <div className="sc-icon">{icon}</div>
      <div className="sc-body">
        <div className="sc-val">
          {loading ? <span className="skel skel-val" /> : (value ?? 0)}
        </div>
        <div className="sc-lbl">{label}</div>
      </div>
    </div>
  )
}

/* ── Main ───────────────────────────────────────────────────────────────── */
export default function Overview({ onNavigate }) {
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState(null)

  useEffect(() => {
    let cancelled = false
    api.get('/sessions/dashboard/')
      .then(res  => { if (!cancelled) setData(res.data) })
      .catch(err => { if (!cancelled) setError(err) })
      .finally(  () => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  if (error) {
    return (
      <div className="empty-state">
        <span className="empty-ico"><IcFlag /></span>
        <p className="empty-hd">Could not load dashboard</p>
        <p className="empty-sub">Check your connection and refresh.</p>
      </div>
    )
  }

  const todayExams   = data?.todays_exams  ?? []
  const recentFlags  = data?.recent_flags  ?? []

  return (
    <div className="ov-root">
      {/* Stat cards */}
      <div className="stat-grid">
        <StatCard
          icon={<IcClipboard />}
          label="Assigned Exams"
          value={data?.assigned_exams}
          accent="blue"
          loading={loading}
        />
        <StatCard
          icon={<IcActivity />}
          label="Live Sessions"
          value={data?.live_sessions}
          accent="green"
          loading={loading}
        />
        <StatCard
          icon={<IcFlag />}
          label="Open Flags"
          value={data?.open_flags}
          accent="red"
          loading={loading}
        />
        <StatCard
          icon={<IcCheck />}
          label="Completed Sessions"
          value={data?.completed_sessions}
          accent="purple"
          loading={loading}
        />
      </div>

      {/* Two-column panels */}
      <div className="ov-panels">
        {/* Today's Exams */}
        <div className="panel">
          <div className="panel-hd">
            <span className="panel-title">Today's Exams</span>
            <button className="panel-action" onClick={() => onNavigate('exams')}>
              View all
            </button>
          </div>
          <div className="panel-body">
            {loading ? (
              Array.from({ length: 3 }, (_, i) => (
                <div key={i} className="te-row skel-row">
                  <span className="skel skel-line" />
                  <span className="skel skel-chip" />
                </div>
              ))
            ) : todayExams.length === 0 ? (
              <div className="empty-inline">
                <IcCal />
                <span>No exams scheduled for today</span>
              </div>
            ) : (
              todayExams.map(ex => (
                <div key={ex.id} className="te-row">
                  <div className="te-info">
                    <span className="te-name">{ex.exam_name}</span>
                    <span className="te-meta">{ex.course_code} · {ex.scheduled_time}</span>
                  </div>
                  <span className={`chip chip-${ex.status}`}>{ex.status}</span>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Open Flags */}
        <div className="panel">
          <div className="panel-hd">
            <span className="panel-title">Recent Open Flags</span>
            <button className="panel-action" onClick={() => onNavigate('flags')}>
              Review all
            </button>
          </div>
          <div className="panel-body">
            {loading ? (
              Array.from({ length: 3 }, (_, i) => (
                <div key={i} className="fl-row skel-row">
                  <span className="skel skel-chip-sm" />
                  <span className="skel skel-line" style={{ flex: 1 }} />
                  <span className="skel skel-chip" />
                </div>
              ))
            ) : recentFlags.length === 0 ? (
              <div className="empty-inline">
                <IcCheck />
                <span>No open flags right now</span>
              </div>
            ) : (
              recentFlags.map(f => {
                const sev = f.severity ?? severityFromScore(f.confidence_score)
                return (
                  <div key={f.id} className="fl-row">
                    <span className={`sev-dot sev-${sev}`} title={sev} />
                    <div className="fl-info">
                      <span className="fl-type">{f.event_type}</span>
                      <span className="fl-meta">Student {f.student_id} · {fmtDate(f.flagged_at)}</span>
                    </div>
                    <span className="chip chip-pending">pending</span>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
