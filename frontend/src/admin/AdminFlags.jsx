import { useState, useEffect } from 'react'
import api from '../api/axios'

export default function AdminFlags({ sessionId, sessionName }) {
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true); setData(null)
    if (!sessionId) { setLoading(false); return }
    api.get('/sessions/admin/flag-analytics/', { params: { session_id: sessionId } })
      .then(r => setData(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [sessionId])

  if (!sessionId) {
    return (
      <div>
        <div className="pg-head">
          <div className="pg-title">Flag Analytics</div>
          <div className="pg-sub">Aggregated flag data across all exams and proctors</div>
        </div>
        <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-3)' }}>
          <div style={{ fontWeight: 600, fontSize: 15, color: 'var(--text)', marginBottom: 6 }}>No active session</div>
          <div style={{ fontSize: 13 }}>Set a current academic session in Settings.</div>
        </div>
      </div>
    )
  }

  const examBreakdown = data?.exam_breakdown   ?? []
  const typeBreakdown = data?.type_breakdown   ?? []
  const backlog       = data?.proctor_backlog  ?? []
  const totalFlags    = data?.total_flags ?? 0

  // Colors for type distribution panel
  const TYPE_COLORS = ['#EF4444','#F59E0B','#8B5CF6','#4A72FF','#9AA0B5']

  // Max bar calculation
  const maxExamCount    = examBreakdown.length > 0 ? Math.max(...examBreakdown.map(e => e.total_flags ?? e.flag_count ?? e.count ?? 0)) : 1
  const maxBacklogCount = backlog.length > 0        ? Math.max(...backlog.map(p => p.open_flags))   : 1

  function examBarColor(ex) {
    const unreviewed = ex.unreviewed_count ?? ex.open_flags ?? 0
    if (ex.status === 'completed' && unreviewed === 0) return 'var(--text-3)'
    if (unreviewed >= 5) return 'var(--er)'
    if (unreviewed > 0) return 'var(--wn)'
    return 'var(--ok)'
  }

  return (
    <div>
      <div className="pg-head">
        <div className="pg-title">Flag Analytics</div>
        <div className="pg-sub">Aggregated flag data across all exams and proctors</div>
      </div>

      {/* 2-column analytics grid */}
      <div className="analytics-grid">

        {/* Card 1: Flags by Exam (ranked) */}
        <div className="analy-card">
          <div className="analy-hd">
            <div className="analy-title">Flags by Exam</div>
            <div className="analy-sub">Open flags per exam</div>
          </div>
          {loading ? (
            <div style={{ padding: '20px', color: 'var(--text-3)', fontSize: 13 }}>Loading...</div>
          ) : examBreakdown.length === 0 ? (
            <div style={{ padding: '20px', color: 'var(--text-3)', fontSize: 13 }}>No flags raised yet.</div>
          ) : [...examBreakdown].sort((a,b) => (b.total_flags ?? b.flag_count ?? b.count ?? 0) - (a.total_flags ?? a.flag_count ?? a.count ?? 0)).map((ex, i) => {
            const total = ex.total_flags ?? ex.flag_count ?? ex.count ?? 0
            const unreviewed = ex.unreviewed_count ?? ex.open_flags ?? 0
            const pct = maxExamCount > 0 ? (total / maxExamCount) * 100 : 0
            const barColor = examBarColor(ex)
            const sub2 = ex.status === 'completed' && unreviewed === 0
              ? `${ex.course_code} · Completed`
              : `${ex.course_code} · ${unreviewed} unreviewed`
            return (
              <div key={i} className="analy-row">
                <div className="analy-rank">{i + 1}</div>
                <div className="analy-nm">
                  <div className="analy-main">{ex.exam_name}</div>
                  <div className="analy-sub2">{sub2}</div>
                </div>
                <div className="analy-bar-wrap">
                  <div className="analy-bar" style={{ width: `${pct}%`, background: barColor }} />
                </div>
                <div className="analy-cnt">{total}</div>
              </div>
            )
          })}
        </div>

        {/* Card 2: Proctor Backlog (ranked) */}
        <div className="analy-card">
          <div className="analy-hd">
            <div className="analy-title">Proctor Backlog</div>
            <div className="analy-sub">Open flags awaiting review</div>
          </div>
          {loading ? (
            <div style={{ padding: '20px', color: 'var(--text-3)', fontSize: 13 }}>Loading...</div>
          ) : backlog.length === 0 ? (
            <div style={{ padding: '20px', color: 'var(--text-3)', fontSize: 13 }}>No proctor backlog data.</div>
          ) : [...backlog].sort((a,b) => b.open_flags - a.open_flags).map((p, i) => {
            const pct = maxBacklogCount > 0 ? (p.open_flags / maxBacklogCount) * 100 : 0
            const barColor = p.open_flags >= 10 ? '#EF4444' : p.open_flags >= 5 ? '#F59E0B' : '#4A72FF'
            return (
              <div key={i} className="analy-row">
                <div className="analy-rank">{i + 1}</div>
                <div className="analy-nm">
                  <div className="analy-main">{p.name}</div>
                  <div className="analy-sub2">{p.assigned_exams ?? 0} exams assigned</div>
                </div>
                <div className="analy-bar-wrap">
                  <div className="analy-bar" style={{ width: `${pct}%`, background: barColor }} />
                </div>
                <div className="analy-cnt">{p.open_flags}</div>
              </div>
            )
          })}
        </div>

      </div>

      {/* Type panel — flag type distribution */}
      <div className="type-panel">
        <div className="analy-hd">
          <div className="analy-title">Flag Type Distribution</div>
          <div className="analy-sub">{totalFlags} total open flag{totalFlags !== 1 ? 's' : ''} across all exams</div>
        </div>
        {loading ? (
          <div style={{ padding: '20px', color: 'var(--text-3)', fontSize: 13 }}>Loading...</div>
        ) : typeBreakdown.length === 0 ? (
          <div style={{ padding: '14px 20px', fontSize: 13, color: 'var(--text-3)' }}>No type data available.</div>
        ) : [...typeBreakdown].sort((a,b) => b.count - a.count).map((t, i) => {
          const typeName = t.flag_type ?? t.type ?? t.name ?? 'Unknown'
          const pct      = totalFlags > 0 ? Math.round((t.count / totalFlags) * 100) : 0
          const color    = TYPE_COLORS[i % TYPE_COLORS.length]
          return (
            <div key={i} className="type-row">
              <div className="type-dot" style={{ background: color }} />
              <div className="type-nm">{typeName}</div>
              <div className="type-bar-wrap">
                <div className="type-bar" style={{ width: `${pct}%`, background: color }} />
              </div>
              <div className="type-pct">{pct}%</div>
              <div className="type-cnt">{t.count} flag{t.count !== 1 ? 's' : ''}</div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
