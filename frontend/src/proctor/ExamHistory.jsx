import { useState, useEffect, useCallback, useRef } from 'react'
import api from '../api/axios'

/* ── Icons ─────────────────────────────────────────────────────────────── */
const IcCal     = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2"/>
    <path d="M16 2v4M8 2v4M3 10h18"/>
  </svg>
)
const IcChevron = ({ dir = 'down' }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"
    style={{ transform: dir === 'up' ? 'rotate(180deg)' : undefined }}>
    <polyline points="6 9 12 15 18 9"/>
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

const SEMESTERS = [
  { key: 'first',  label: '1st Semester' },
  { key: 'second', label: '2nd Semester' },
]

/* ── Session dropdown ───────────────────────────────────────────────────── */
function SessionPicker({ sessions, value, onChange }) {
  const [open, setOpen] = useState(false)
  const selected = sessions.find(s => s.id === value)

  return (
    <div className="sess-pick">
      <button className="sess-btn" onClick={() => setOpen(o => !o)}>
        <IcCal />
        <span>{selected?.name ?? 'Select Session'}</span>
        <span className="sess-chevron"><IcChevron dir={open ? 'up' : 'down'} /></span>
      </button>
      {open && (
        <div className="sess-drop" onClick={e => e.stopPropagation()}>
          {sessions.length === 0 && <div className="sess-none">No sessions found</div>}
          {sessions.map(s => (
            <button
              key={s.id}
              className={`sess-opt${s.id === value ? ' on' : ''}`}
              onClick={() => { onChange(s.id); setOpen(false) }}
            >
              {s.name}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

/* ── Exam row ───────────────────────────────────────────────────────────── */
function ExamRow({ exam, onSelect }) {
  return (
    <tr className="exam-row" onClick={() => onSelect(exam)} tabIndex={0}
      onKeyDown={e => e.key === 'Enter' && onSelect(exam)}>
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
      <td className="td-num">{exam.total_flags ?? exam.open_flags ?? 0}</td>
    </tr>
  )
}

/* ── Main ───────────────────────────────────────────────────────────────── */
export default function ExamHistory({ onSelectExam }) {
  const [sessions,      setSessions]      = useState([])
  const [sessLoading,   setSessLoading]   = useState(true)
  const [activeSession, setActiveSession] = useState(null)
  const [semester,      setSemester]      = useState(
    () => sessionStorage.getItem('eh_semester') ?? 'first'
  )
  const [exams,         setExams]         = useState([])
  const [examsLoading,  setExamsLoading]  = useState(true)   // true from the start
  const [examsError,    setExamsError]    = useState(null)
  const [contentKey,    setContentKey]    = useState(0)       // bumped on each successful load → triggers fade
  const hasLoaded = useRef(false)                             // true after first successful fetch

  /* Persist semester selection */
  useEffect(() => {
    sessionStorage.setItem('eh_semester', semester)
  }, [semester])

  /* Persist session selection */
  useEffect(() => {
    if (activeSession) sessionStorage.setItem('eh_session', activeSession)
  }, [activeSession])

  /* Load academic sessions, restoring last selection if available */
  useEffect(() => {
    api.get('/institutions/academic-sessions/')
      .then(res => {
        const raw  = res.data?.results ?? res.data ?? []
        // Most recently created session first (latest academic year at the top)
        const list = [...raw].sort((a, b) => (a.name ?? '').localeCompare(b.name ?? ''))
        setSessions(list)
        if (list.length > 0) {
          const saved  = sessionStorage.getItem('eh_session')
          const match  = list.find(s => s.id === saved)
          setActiveSession(match ? match.id : list[0].id)
          // examsLoading stays true — loadExams will clear it when done
        } else {
          setExamsLoading(false)  // no sessions → nothing to load
        }
      })
      .catch(() => { setExamsLoading(false) })
      .finally(() => setSessLoading(false))
  }, [])

  /* Load completed exams when filters change */
  const loadExams = useCallback(() => {
    if (!activeSession) return
    // Only show the skeleton on the very first load; after that keep old content
    // visible while the new request is in-flight (stale-while-revalidate).
    if (!hasLoaded.current) setExamsLoading(true)
    setExamsError(null)
    api.get('/exams/my-exams/', {
      params: { academic_session: activeSession, semester, status: 'completed' },
    })
      .then(res => {
        setExams(res.data?.results ?? res.data ?? [])
        setContentKey(k => k + 1)
        hasLoaded.current = true
      })
      .catch(err => setExamsError(err))
      .finally(() => setExamsLoading(false))
  }, [activeSession, semester])

  useEffect(() => { loadExams() }, [loadExams])

  /* Close dropdown on outside click */
  useEffect(() => {
    const close = () => {}
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [])

  return (
    <div className="eh-root">
      {/* Session + semester selectors */}
      <div className="sess-bar">
        {sessLoading ? (
          <span className="skel skel-row-full" style={{ width: 180, height: 38, borderRadius: 9 }} />
        ) : (
          <SessionPicker
            sessions={sessions}
            value={activeSession}
            onChange={setActiveSession}
          />
        )}

        <div className="sem-pills">
          {SEMESTERS.map(s => (
            <button
              key={s.key}
              className={`sem-pill${semester === s.key ? ' on' : ''}`}
              onClick={() => setSemester(s.key)}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* Table */}
      {sessLoading || examsLoading ? (
        <div className="tbl-wrap">
          <table className="exam-tbl">
            <thead>
              <tr>
                <th>Exam</th><th>Date</th><th>Status</th><th>Students</th><th>Total Flags</th>
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: 5 }, (_, i) => (
                <tr key={i} className="skel-trow">
                  <td colSpan="5"><span className="skel skel-row-full" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : !activeSession ? (
        <div key="no-session" className="tab-fade empty-state">
          <span className="empty-ico"><IcCal /></span>
          <p className="empty-hd">No academic sessions found</p>
          <p className="empty-sub">Contact your institution administrator to set up sessions.</p>
        </div>
      ) : examsError ? (
        <div key="error" className="tab-fade empty-state">
          <span className="empty-ico"><IcCal /></span>
          <p className="empty-hd">Could not load exam history</p>
          <p className="empty-sub">Check your connection and try again.</p>
          <button className="btn-retry" onClick={loadExams}>Retry</button>
        </div>
      ) : exams.length === 0 ? (
        <div key={contentKey} className="tab-fade empty-state">
          <span className="empty-ico"><IcCal /></span>
          <p className="empty-hd">No completed exams</p>
          <p className="empty-sub">No completed exams found for this session and semester.</p>
        </div>
      ) : (
        <div key={contentKey} className="tab-fade tbl-wrap">
          <table className="exam-tbl">
            <thead>
              <tr>
                <th>Exam</th>
                <th>Date</th>
                <th>Status</th>
                <th className="td-num">Students</th>
                <th className="td-num">Total Flags</th>
              </tr>
            </thead>
            <tbody>
              {exams.map(ex => (
                <ExamRow key={ex.id} exam={ex} onSelect={onSelectExam} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
