import { useState, useEffect, useCallback } from 'react'
import api from '../api/axios'

/* ── Icons ─────────────────────────────────────────────────────────────── */
const IcArrow = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="15 18 9 12 15 6"/>
  </svg>
)
const IcUser = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
    <circle cx="12" cy="7" r="4"/>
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
const IcChevron = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="6 9 12 15 18 9"/>
  </svg>
)

/* ── Helpers ────────────────────────────────────────────────────────────── */
const FLAG_LABELS = {
  face_not_visible:  'Face Not Visible',
  head_turn:         'Head Turn Detected',
  gaze_off_screen:   'Gaze Off Screen',
  phone_detected:    'Phone Detected',
  audio_detected:    'Audio / Voice Detected',
  tab_hidden:        'Tab Hidden',
  focus_lost:        'Window Focus Lost',
  fullscreen_exit:   'Fullscreen Exited',
  copy_attempt:      'Copy Attempt',
  paste_attempt:     'Paste Attempt',
  right_click:       'Right Click',
  devtools_open:     'Dev Tools Opened',
  keyboard_shortcut: 'Keyboard Shortcut',
}
const flagLabel = type => FLAG_LABELS[type] ?? type

function fmtDt(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString([], {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

function fmtDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })
}

/* ── Student sessions panel ─────────────────────────────────────────────── */
function StudentRow({ session, selected, onSelect }) {
  const risk = session.risk_score ?? 'low'
  return (
    <div
      className={`sd-row${selected ? ' on' : ''}`}
      onClick={() => onSelect(session)}
      role="button"
      tabIndex={0}
      onKeyDown={e => e.key === 'Enter' && onSelect(session)}
    >
      <div className="sd-av"><IcUser /></div>
      <div className="sd-info">
        <span className="sd-name">{session.lms_student_name}</span>
        <span className="sd-id">{session.lms_student_id}</span>
      </div>
      <div className="sd-right">
        <span className={`risk-chip risk-${risk}`}>{risk}</span>
        {session.total_flags > 0 && (
          <span className="flag-count-sm"><IcFlag />{session.total_flags}</span>
        )}
      </div>
    </div>
  )
}

/* ── Flag detail row ────────────────────────────────────────────────────── */
function FlagRow({ flag }) {
  const sev = flag.severity ?? 'low'
  const verdict = flag.verdict
  return (
    <div className="fe-row">
      <span className={`sev-dot sev-${sev}`} title={sev} />
      <div className="fe-body">
        <div className="fe-top">
          <span className="fe-type">{flagLabel(flag.event_type)}</span>
          <span className="fe-conf">{flag.confidence_score != null
            ? `${(flag.confidence_score * 100).toFixed(0)}% confidence`
            : ''}</span>
        </div>
        <div className="fe-meta">
          <span>{fmtDt(flag.timestamp ?? flag.flagged_at)}</span>
          {flag.status === 'reviewed' && (
            <span className={`verdict-chip verdict-${verdict}`}>
              {verdict === 'valid' ? 'Confirmed' : 'Dismissed'}
            </span>
          )}
          {flag.status === 'pending' && (
            <span className="chip chip-pending">Pending</span>
          )}
        </div>
        {flag.evidence_url && (
          <div className="ev-wrap ev-thumb" style={{ marginTop: 6 }}>
            <div className="ev-label">
              {flag.evidence_url.endsWith('.wav') || flag.evidence_url.includes('/audio/')
                ? 'Audio evidence'
                : flag.evidence_url.endsWith('.webm') || flag.evidence_url.includes('/snippets/')
                ? 'Video clip'
                : 'Evidence snapshot'}
            </div>
            {flag.evidence_url.endsWith('.wav') || flag.evidence_url.includes('/audio/')
              ? <audio src={flag.evidence_url} controls className="ev-audio" preload="metadata" />
              : flag.evidence_url.endsWith('.webm') || flag.evidence_url.includes('/snippets/')
              ? <video src={flag.evidence_url} className="ev-img" controls muted preload="metadata" />
              : <img
                  src={flag.evidence_url}
                  alt="flag evidence"
                  className="ev-img"
                  onError={e => { e.currentTarget.parentElement.style.display = 'none' }}
                />
            }
          </div>
        )}
        {flag.comments && (
          <div className="fe-comment">{flag.comments}</div>
        )}
        {flag.reviewed_by_name && (
          <div className="fe-reviewer">Reviewed by {flag.reviewed_by_name}</div>
        )}
      </div>
    </div>
  )
}

/* ── Snapshot timeline ──────────────────────────────────────────────────── */
function SnapshotTimeline({ sessionId }) {
  const [snaps,   setSnaps]   = useState([])
  const [loading, setLoading] = useState(true)
  const [open,    setOpen]    = useState(false)
  const [zoom,    setZoom]    = useState(null)

  useEffect(() => {
    if (!sessionId) return
    setLoading(true)
    api.get(`/sessions/${sessionId}/snapshots/`)
      .then(res => setSnaps(res.data ?? []))
      .catch(() => setSnaps([]))
      .finally(() => setLoading(false))
  }, [sessionId])

  if (!loading && snaps.length === 0) return null

  return (
    <div className="snap-section">
      <button className="snap-toggle" onClick={() => setOpen(o => !o)}>
        <span>Identity Timeline</span>
        <span className="snap-count">{loading ? '...' : snaps.length} snapshots</span>
        <span className={`fc-chev${open ? ' up' : ''}`}><IcChevron /></span>
      </button>

      {open && (
        <div className="snap-grid">
          {loading
            ? Array.from({ length: 6 }, (_, i) => (
                <div key={i} className="snap-thumb skel-row">
                  <span className="skel" style={{ width: '100%', height: 80, borderRadius: 6 }} />
                </div>
              ))
            : snaps.map(s => (
                <div key={s.id} className="snap-thumb" onClick={() => setZoom(s)}>
                  <img
                    src={s.image_url}
                    alt={fmtDt(s.captured_at)}
                    loading="lazy"
                    onError={e => { e.currentTarget.parentElement.style.display = 'none' }}
                  />
                  <span className="snap-ts">{fmtDt(s.captured_at)}</span>
                </div>
              ))
          }
        </div>
      )}

      {zoom && (
        <div className="modal-wrap open" onClick={() => setZoom(null)}>
          <div className="modal snap-modal" onClick={e => e.stopPropagation()}>
            <div className="modal-hd">
              <span className="modal-title">Snapshot — {fmtDt(zoom.captured_at)}</span>
              <button className="sheet-x" onClick={() => setZoom(null)}>&#x2715;</button>
            </div>
            <img src={zoom.image_url} alt="snapshot" style={{ width: '100%', maxHeight: 500, objectFit: 'contain' }} />
          </div>
        </div>
      )}
    </div>
  )
}

/* ── Main ───────────────────────────────────────────────────────────────── */
export default function ExamDetail({ exam, onBack, backLabel = 'Back' }) {
  const [sessions,      setSessions]      = useState([])
  const [sessLoading,   setSessLoading]   = useState(true)
  const [sessError,     setSessError]     = useState(null)

  const [activeSession, setActiveSession] = useState(null)
  const [flags,         setFlags]         = useState([])
  const [flagsLoading,  setFlagsLoading]  = useState(false)

  /* Load all proctoring sessions for this exam */
  useEffect(() => {
    if (!exam?.id) return
    setSessLoading(true)
    api.get('/sessions/', { params: { exam_record: exam.id } })
      .then(res => {
        const list = res.data?.results ?? res.data ?? []
        setSessions(list)
        if (list.length > 0) setActiveSession(list[0])
      })
      .catch(err => setSessError(err))
      .finally(() => setSessLoading(false))
  }, [exam?.id])

  /* Load all flags for the exam when a session is selected */
  useEffect(() => {
    if (!exam?.id) return
    setFlagsLoading(true)
    api.get('/sessions/flags/', { params: { exam_record: exam.id } })
      .then(res => setFlags(res.data?.results ?? res.data ?? []))
      .catch(() => setFlags([]))
      .finally(() => setFlagsLoading(false))
  }, [exam?.id])

  /* Flags for the currently selected session */
  const sessionFlags = activeSession
    ? flags.filter(f => f.session_id === activeSession.id)
    : flags

  /* Summary stats for the exam */
  const totalStudents  = sessions.length
  const totalFlags     = flags.length
  const reviewedFlags  = flags.filter(f => f.status === 'reviewed').length
  const confirmedFlags = flags.filter(f => f.verdict === 'valid').length

  return (
    <div className="ed-root">
      {/* Back button + exam header */}
      <div className="ed-hd">
        <button className="back-btn" onClick={onBack}>
          <IcArrow /> {backLabel}
        </button>
        <div className="ed-title-row">
          <h2 className="ed-title">{exam?.exam_name ?? exam?.name}</h2>
          <span className="ed-code">{exam?.exam_code}</span>
        </div>
        <div className="ed-subtitle">
          {exam?.course_code && <span>{exam.course_code}</span>}
          {exam?.scheduled_date && <span>{fmtDate(exam.scheduled_date)}</span>}
          {exam?.academic_session_name && <span>{exam.academic_session_name}</span>}
        </div>
      </div>

      {/* Summary stat row */}
      <div className="ed-stats">
        <div className="ed-stat">
          <span className="ed-stat-val">{totalStudents}</span>
          <span className="ed-stat-lbl">Students</span>
        </div>
        <div className="ed-stat">
          <span className="ed-stat-val">{totalFlags}</span>
          <span className="ed-stat-lbl">Total Flags</span>
        </div>
        <div className="ed-stat">
          <span className="ed-stat-val">{reviewedFlags}</span>
          <span className="ed-stat-lbl">Reviewed</span>
        </div>
        <div className="ed-stat">
          <span className="ed-stat-val">{confirmedFlags}</span>
          <span className="ed-stat-lbl">Confirmed</span>
        </div>
      </div>

      {/* Split layout: student list + flag detail */}
      <div className="ed-body">
        {/* Student list */}
        <div className="ed-left">
          <div className="ed-panel-hd">Students ({totalStudents})</div>
          {sessLoading ? (
            Array.from({ length: 4 }, (_, i) => (
              <div key={i} className="sd-row skel-row">
                <span className="skel skel-av" />
                <span className="skel skel-line" style={{ flex: 1 }} />
              </div>
            ))
          ) : sessError ? (
            <div className="empty-inline"><IcFlag /><span>Failed to load students</span></div>
          ) : sessions.length === 0 ? (
            <div className="empty-inline"><IcUser /><span>No sessions for this exam</span></div>
          ) : (
            sessions.map(s => (
              <StudentRow
                key={s.id}
                session={s}
                selected={activeSession?.id === s.id}
                onSelect={setActiveSession}
              />
            ))
          )}
        </div>

        {/* Flags for selected student */}
        <div className="ed-right">
          <div className="ed-panel-hd">
            {activeSession
              ? `Flags for ${activeSession.lms_student_name}`
              : 'All Flags'}
            {activeSession && (
              <button
                className="panel-action"
                style={{ marginLeft: 'auto' }}
                onClick={() => setActiveSession(null)}
              >
                Show all
              </button>
            )}
          </div>
          {flagsLoading ? (
            Array.from({ length: 3 }, (_, i) => (
              <div key={i} className="fe-row skel-row">
                <span className="skel skel-chip-sm" />
                <span className="skel skel-line" style={{ flex: 1 }} />
              </div>
            ))
          ) : sessionFlags.length === 0 ? (
            <div className="empty-inline">
              <IcCheck />
              <span>
                {activeSession
                  ? 'No flags for this student'
                  : 'No flags recorded for this exam'}
              </span>
            </div>
          ) : (
            sessionFlags.map(f => <FlagRow key={f.id} flag={f} />)
          )}

          {/* Identity audit trail — only shown for a specific student */}
          {activeSession && (
            <SnapshotTimeline sessionId={activeSession.id} />
          )}
        </div>
      </div>
    </div>
  )
}
