import { useState, useEffect } from 'react'
import api from '../api/axios'

function fmt(t) {
  if (!t) return ''
  const [h, m] = t.split(':')
  const hr = parseInt(h, 10)
  return `${hr % 12 || 12}:${m} ${hr < 12 ? 'AM' : 'PM'}`
}

function statusChip(s) {
  if (s === 'active')   return <span className="chip chip-active">Live</span>
  if (s === 'upcoming') return <span className="chip chip-upcoming">Upcoming</span>
  return <span className="chip chip-completed">Completed</span>
}

function workloadChip(flags) {
  if (flags >= 15) return <span className="chip chip-pending">High load</span>
  if (flags >= 7)  return <span className="chip chip-pending">Medium</span>
  return <span className="chip chip-completed">Low load</span>
}

function workloadDot(flags) {
  if (flags >= 15) return <div className="sev-dot sev-high" />
  if (flags >= 7)  return <div className="sev-dot sev-medium" />
  return <div className="sev-dot sev-low" />
}

const IcDoc   = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
const IcUsers = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
const IcVideo = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2"/></svg>
const IcFlag  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>

export default function AdminOverview({ sessionId, sessionName, onGoTo }) {
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    setData(null)
    if (!sessionId) { setLoading(false); return }
    api.get('/sessions/admin/overview/', { params: { session_id: sessionId } })
      .then(r => setData(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [sessionId])

  if (!sessionId) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-3)' }}>
        <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--text)', marginBottom: 6 }}>No active session</div>
        <div style={{ fontSize: 13 }}>Go to Settings to set a current academic session.</div>
        <button className="btn-primary" style={{ margin: '18px auto 0', display: 'flex' }} onClick={() => onGoTo('settings')}>Go to Settings</button>
      </div>
    )
  }

  if (loading) {
    return (
      <div>
        <div className="stat-grid" style={{ marginBottom: 20 }}>
          {[0,1,2,3].map(i => (
            <div key={i} className="stat-card" style={{ opacity: .5 }}>
              <div className="sc-icon" style={{ background: 'var(--bg)' }} />
              <div className="sc-body">
                <div className="skel-val skel" style={{ marginBottom: 8 }} />
                <div className="skel-line skel" style={{ width: 80 }} />
              </div>
            </div>
          ))}
        </div>
        <div className="ov-panels">
          {[0,1].map(i => <div key={i} className="panel" style={{ height: 220, opacity: .4 }} />)}
        </div>
      </div>
    )
  }

  const stats = [
    { val: data?.total_exams ?? 0,       lbl: 'Total Exams',       accent: 'accent-blue',   Icon: IcDoc },
    { val: data?.proctors_involved ?? 0, lbl: 'Proctors Involved', accent: 'accent-green',  Icon: IcUsers },
    { val: data?.live_now ?? 0,          lbl: 'Live Now',          accent: 'accent-red',    Icon: IcVideo },
    { val: data?.open_flags ?? 0,        lbl: 'Open Flags',        accent: 'accent-purple', Icon: IcFlag },
  ]

  const todaysExams = data?.todays_exams    ?? []
  const workload    = data?.proctor_workload ?? []

  return (
    <div>
      {/* No pg-head — starts directly with stat-grid (matches demo) */}
      <div className="stat-grid">
        {stats.map(({ val, lbl, accent, Icon }) => (
          <div key={lbl} className={`stat-card ${accent}`}>
            <div className="sc-icon"><Icon /></div>
            <div className="sc-body">
              <div className="sc-val">{val}</div>
              <div className="sc-lbl">{lbl}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="ov-panels">
        <div className="panel">
          <div className="panel-hd">
            <div className="panel-title">Today's Exams</div>
            <button className="panel-action" onClick={() => onGoTo('exams')}>View all</button>
          </div>
          <div className="panel-body">
            {todaysExams.length === 0 ? (
              <div className="empty-inline">No exams scheduled today in this session.</div>
            ) : todaysExams.map(e => (
              <div key={e.id} className="te-row">
                <div className="te-info">
                  <span className="te-name">{e.exam_name}</span>
                  <span className="te-meta">{e.course_code} &middot; {fmt(e.scheduled_time)}</span>
                </div>
                {statusChip(e.status)}
              </div>
            ))}
          </div>
        </div>

        <div className="panel">
          <div className="panel-hd">
            <div className="panel-title">Proctor Workload</div>
            <button className="panel-action" onClick={() => onGoTo('flags')}>Flag analytics</button>
          </div>
          <div className="panel-body">
            {workload.length === 0 ? (
              <div className="empty-inline">No proctor data for this session.</div>
            ) : workload.map(p => (
              <div key={p.proctor_id} className="fl-row">
                {workloadDot(p.open_flags)}
                <div className="fl-info">
                  <span className="fl-type">{p.name}</span>
                  <span className="fl-meta">{p.open_flags} open flags &middot; {p.assigned_exams} assigned exams</span>
                </div>
                {workloadChip(p.open_flags)}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
