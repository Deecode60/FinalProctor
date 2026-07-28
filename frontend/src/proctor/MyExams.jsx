import { useState, useEffect, useCallback, useMemo } from 'react'
import api from '../api/axios'

/* ── Icons ─────────────────────────────────────────────────────────────── */
const IcCal  = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2"/>
    <path d="M16 2v4M8 2v4M3 10h18"/>
  </svg>
)
const IcFlag = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
    <line x1="12" y1="9" x2="12" y2="13"/>
    <line x1="12" y1="17" x2="12.01" y2="17"/>
  </svg>
)

/* ── Helpers ────────────────────────────────────────────────────────────── */
function fmtDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })
}
function fmtRawTime(t) {
  if (!t) return ''
  return t.slice(0, 5)
}

const STATUS_TABS = [
  { key: '',         label: 'All' },
  { key: 'upcoming', label: 'Upcoming' },
  { key: 'active',   label: 'Active' },
]

/* ── Exam row ───────────────────────────────────────────────────────────── */
function ExamRow({ exam, onSelect }) {
  const clickable = exam.status === 'active'
  return (
    <tr
      className={`exam-row${clickable ? '' : ' row-static'}`}
      onClick={clickable ? () => onSelect(exam) : undefined}
      tabIndex={clickable ? 0 : -1}
      onKeyDown={clickable ? e => e.key === 'Enter' && onSelect(exam) : undefined}
    >
      <td>
        <div className="er-name">{exam.exam_name}</div>
        <div className="er-course">{exam.course_code ?? exam.course_name}</div>
      </td>
      <td>
        {fmtDate(exam.scheduled_date)}
        <br />
        <span className="er-time">{fmtRawTime(exam.scheduled_time)}</span>
      </td>
      <td><span className={`chip chip-${exam.status}`}>{exam.status}</span></td>
      <td className="td-num">{exam.student_count ?? 0}</td>
      <td className="td-num">
        {(exam.open_flags ?? 0) > 0
          ? <span className="flag-pill"><IcFlag />{exam.open_flags}</span>
          : <span className="muted">0</span>}
      </td>
    </tr>
  )
}

/* ── Main ───────────────────────────────────────────────────────────────── */
export default function MyExams({ onSelectExam }) {
  const [statusTab,    setStatusTab]    = useState('')
  const [allExams,     setAllExams]     = useState([])
  const [examsLoading, setExamsLoading] = useState(true)
  const [examsError,   setExamsError]   = useState(null)

  // Fetch all non-completed exams once; tabs filter client-side (instant, no API re-call)
  const loadExams = useCallback(() => {
    setExamsLoading(true); setExamsError(null)
    api.get('/exams/my-exams/')
      .then(res => {
        const all = res.data?.results ?? res.data ?? []
        setAllExams(all.filter(e => e.status !== 'completed'))
      })
      .catch(err => setExamsError(err))
      .finally(() => setExamsLoading(false))
  }, [])

  useEffect(() => { loadExams() }, [loadExams])

  // Client-side filter — instant, no loading state between tabs
  const exams = useMemo(() => {
    if (!statusTab) return allExams
    return allExams.filter(e => e.status === statusTab)
  }, [allExams, statusTab])

  const TABLE_HEAD = (
    <thead>
      <tr>
        <th>Exam</th><th>Scheduled</th><th>Status</th>
        <th className="td-num">Students</th><th className="td-num">Open Flags</th>
      </tr>
    </thead>
  )

  return (
    <div className="me-root">
      {/* Status tabs */}
      <div className="tab-bar" style={{ marginBottom: 16 }}>
        {STATUS_TABS.map(t => (
          <button
            key={t.key}
            className={`tab-btn${statusTab === t.key ? ' on' : ''}`}
            onClick={() => setStatusTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Content — skeleton only on initial load; tab switches are instant + fade */}
      {examsLoading ? (
        <div className="tbl-wrap">
          <table className="exam-tbl">
            {TABLE_HEAD}
            <tbody>
              {Array.from({ length: 5 }, (_, i) => (
                <tr key={i} className="skel-trow">
                  <td colSpan="5"><span className="skel skel-row-full" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : examsError ? (
        <div className="tab-fade empty-state">
          <span className="empty-ico"><IcCal /></span>
          <p className="empty-hd">Could not load exams</p>
          <p className="empty-sub">Check your connection and try again.</p>
          <button className="btn-retry" onClick={loadExams}>Retry</button>
        </div>
      ) : (
        <div key={statusTab} className="tab-fade">
          {exams.length === 0 ? (
            <div className="empty-state">
              <span className="empty-ico"><IcCal /></span>
              <p className="empty-hd">
                {statusTab === 'upcoming' ? 'No upcoming exams'
               : statusTab === 'active'   ? 'No active exams right now'
               : 'No current or upcoming exams'}
              </p>
              <p className="empty-sub">
                {statusTab
                  ? `No ${statusTab} exams are assigned to you.`
                  : 'Past exams are available under Exam History.'}
              </p>
            </div>
          ) : (
            <div className="tbl-wrap">
              <table className="exam-tbl">
                {TABLE_HEAD}
                <tbody>
                  {exams.map(ex => (
                    <ExamRow key={ex.id} exam={ex} onSelect={onSelectExam} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
