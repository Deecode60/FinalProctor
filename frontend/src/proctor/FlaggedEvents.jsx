import { useState, useEffect, useCallback, useRef } from 'react'
import api from '../api/axios'

/* ── Icons ─────────────────────────────────────────────────────────────── */
const IcFlag    = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
const IcCheck   = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
const IcChevron = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
const IcRefresh = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>

/* ── Helpers ────────────────────────────────────────────────────────────── */
function fmtDt(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

const TABS = [
  { key: '',         label: 'All Open' },
  { key: 'pending',  label: 'Pending' },
  { key: 'reviewed', label: 'Reviewed' },
]

const SEV_ORDER = { high: 0, medium: 1, low: 2 }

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

function flagLabel(type) {
  return FLAG_LABELS[type] ?? type
}

/* ── Review modal ───────────────────────────────────────────────────────── */
function ReviewModal({ flag, onClose, onDone }) {
  const [verdict,  setVerdict]  = useState('')
  const [comments, setComments] = useState('')
  const [saving,   setSaving]   = useState(false)
  const [err,      setErr]      = useState('')
  const [cached,   setCached]   = useState(null)   // keep content during close animation

  useEffect(() => {
    if (flag) {
      setCached(flag)
      setVerdict(''); setComments(''); setErr('')
    }
  }, [flag?.id])

  const open = !!flag
  const f    = flag ?? cached

  async function submit() {
    if (!f) return
    if (!verdict) { setErr('Choose a verdict before submitting.'); return }
    setSaving(true); setErr('')
    try {
      const res = await api.post(`/sessions/flags/${f.id}/review/`, { verdict, comments })
      onDone(res.data)
    } catch (e) {
      const err = e.response?.data?.error ?? {}
      setErr(err.message ?? 'Something went wrong.')
    } finally {
      setSaving(false)
    }
  }

  const sev = f?.severity ?? 'low'

  return (
    <div className={`modal-wrap${open ? ' open' : ''}`} onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="modal-hd">
          <span className="modal-title">Review Flag</span>
          <button className="sheet-x" onClick={onClose}>&#x2715;</button>
        </div>

        {/* Flag summary */}
        {f && <>
        <div className="modal-flag-sum">
          <span className={`sev-dot sev-${sev}`} style={{ width: 10, height: 10 }} />
          <span className="mfs-type">{flagLabel(f.event_type)}</span>
          <span className="mfs-conf">
            {f.confidence_score != null ? `${(f.confidence_score * 100).toFixed(0)}%` : ''}
          </span>
        </div>
        <div className="modal-meta">
          <span>Student: <strong>{f.student_name ?? f.student_id}</strong></span>
          <span>{fmtDt(f.timestamp ?? f.flagged_at)}</span>
        </div>

        {/* Evidence — audio clip / video clip / snapshot */}
        {f.evidence_url && (
          <div className="ev-wrap">
            <div className="ev-label">
              {f.evidence_url.endsWith('.wav') || f.evidence_url.includes('/audio/')
                ? 'Audio evidence'
                : f.evidence_url.endsWith('.webm') || f.evidence_url.includes('/snippets/')
                ? 'Video clip'
                : 'Evidence snapshot'}
            </div>
            {f.evidence_url.endsWith('.wav') || f.evidence_url.includes('/audio/')
              ? (
                <audio src={f.evidence_url} controls className="ev-audio" preload="metadata" />
              )
              : f.evidence_url.endsWith('.webm') || f.evidence_url.includes('/snippets/')
              ? (
                <video src={f.evidence_url} className="ev-img" controls muted preload="metadata" />
              )
              : (
                <img
                  src={f.evidence_url}
                  alt="flag evidence"
                  className="ev-img"
                  onError={e => { e.currentTarget.style.display = 'none' }}
                />
              )
            }
          </div>
        )}

        {/* Verdict choice */}
        <div className="verdict-opts">
          <button
            className={`vo-btn vo-confirm${verdict === 'valid' ? ' on' : ''}`}
            onClick={() => setVerdict('valid')}
          >
            <IcCheck /> Confirm violation
          </button>
          <button
            className={`vo-btn vo-dismiss${verdict === 'invalid' ? ' on' : ''}`}
            onClick={() => setVerdict('invalid')}
          >
            &#x2715; Dismiss
          </button>
        </div>

        {/* Comments */}
        <div className="field-grp" style={{ marginTop: 16 }}>
          <label>Comments (optional)</label>
          <textarea
            className="field-inp"
            rows={3}
            value={comments}
            onChange={e => setComments(e.target.value)}
            placeholder="Add a note about this flag..."
            style={{ resize: 'vertical', minHeight: 72 }}
          />
        </div>

        {err && <span className="sheet-err" style={{ margin: '0 20px' }}>{err}</span>}

        <div className="modal-ft">
          <button className="btn-cancel" onClick={onClose}>Cancel</button>
          <button className="btn-save" disabled={saving || !verdict} onClick={submit}>
            {saving ? <span className="spin" /> : 'Submit Review'}
          </button>
        </div>
        </>}
      </div>
    </div>
  )
}

/* ── Flag card ──────────────────────────────────────────────────────────── */
function FlagCard({ flag, onReview }) {
  const [expanded, setExpanded] = useState(false)
  const sev = flag.severity ?? 'low'

  return (
    <div className={`fc-wrap${expanded ? ' open' : ''}`}>
      <div className="fc-row" onClick={() => setExpanded(o => !o)}>
        <span className={`sev-bar sev-${sev}`} />
        <div className="fc-main">
          <div className="fc-top">
            <span className="fc-type">{flagLabel(flag.event_type)}</span>
            <span className="fc-time">{fmtDt(flag.timestamp ?? flag.flagged_at)}</span>
          </div>
          <div className="fc-sub">
            <span className="fc-student">{flag.student_name ?? `Student ${flag.student_id}`}</span>
            {flag.exam_name && <span className="fc-exam">{flag.exam_name}</span>}
          </div>
        </div>
        <div className="fc-right">
          <span className={`chip chip-${flag.status}`}>{flag.status}</span>
          <span className={`fc-chev${expanded ? ' up' : ''}`}><IcChevron /></span>
        </div>
      </div>

      {expanded && (
        <div className="fc-detail">
          <div className="fc-detail-grid">
            <div>
              <div className="fd-lbl">Confidence</div>
              <div className="fd-val">
                {flag.confidence_score != null
                  ? `${(flag.confidence_score * 100).toFixed(0)}%`
                  : 'N/A'}
              </div>
            </div>
            <div>
              <div className="fd-lbl">Severity</div>
              <div className={`fd-val sev-text sev-text-${sev}`}>{sev}</div>
            </div>
            <div>
              <div className="fd-lbl">Session flags</div>
              <div className="fd-val">{flag.session_total_flags ?? 0}</div>
            </div>
            <div>
              <div className="fd-lbl">Status</div>
              <div className="fd-val">{flag.status}</div>
            </div>
          </div>

          {/* Evidence thumbnail in expanded card */}
          {flag.evidence_url && (
            <div className="ev-wrap ev-thumb">
              <div className="ev-label">
                {flag.evidence_url.endsWith('.wav') || flag.evidence_url.includes('/audio/')
                  ? 'Audio evidence'
                  : flag.evidence_url.endsWith('.webm') || flag.evidence_url.includes('/snippets/')
                  ? 'Video clip'
                  : 'Evidence snapshot'}
              </div>
              {flag.evidence_url.endsWith('.wav') || flag.evidence_url.includes('/audio/')
                ? (
                  <audio src={flag.evidence_url} controls className="ev-audio" preload="metadata" />
                )
                : flag.evidence_url.endsWith('.webm') || flag.evidence_url.includes('/snippets/')
                ? (
                  <video src={flag.evidence_url} className="ev-img" controls muted preload="metadata" />
                )
                : (
                  <img
                    src={flag.evidence_url}
                    alt="flag evidence"
                    className="ev-img"
                    onError={e => { e.currentTarget.parentElement.style.display = 'none' }}
                  />
                )
              }
            </div>
          )}

          {flag.status === 'pending' && (
            <button
              className="btn-review"
              onClick={e => { e.stopPropagation(); onReview(flag) }}
            >
              Review this flag
            </button>
          )}
          {flag.status === 'reviewed' && (
            <div className="fc-verdict">
              <span className={`verdict-chip verdict-${flag.verdict}`}>
                {flag.verdict === 'valid' ? 'Confirmed' : 'Dismissed'}
              </span>
              {flag.reviewed_by_name && (
                <span className="fc-reviewer">by {flag.reviewed_by_name}</span>
              )}
              {flag.comments && <div className="fc-comments">{flag.comments}</div>}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ── Main ───────────────────────────────────────────────────────────────── */
export default function FlaggedEvents() {
  const [flags,        setFlags]        = useState([])
  const [loading,      setLoading]      = useState(true)
  const [error,        setError]        = useState(null)
  const [tab,          setTab]          = useState('')
  const [reviewing,    setReviewing]    = useState(null)
  const [lastRefresh,  setLastRefresh]  = useState(null)
  const intervalRef = useRef(null)

  const load = useCallback(() => {
    api.get('/sessions/flags/')
      .then(res => {
        setFlags(res.data?.results ?? res.data ?? [])
        setLastRefresh(new Date())
        setError(null)
      })
      .catch(err => setError(err))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    load()
    intervalRef.current = setInterval(load, 10_000)
    return () => clearInterval(intervalRef.current)
  }, [load])

  function handleReviewDone(updatedFlag) {
    setFlags(prev => prev.map(f => f.id === updatedFlag.id ? updatedFlag : f))
    setReviewing(null)
  }

  /* Filter by tab */
  const filtered = flags.filter(f => {
    if (tab === '')         return true
    if (tab === 'pending')  return f.status === 'pending'
    if (tab === 'reviewed') return f.status === 'reviewed'
    return true
  }).sort((a, b) => {
    const sd = (SEV_ORDER[a.severity] ?? 2) - (SEV_ORDER[b.severity] ?? 2)
    if (sd !== 0) return sd
    return new Date(b.flagged_at) - new Date(a.flagged_at)
  })

  const pendingCount  = flags.filter(f => f.status === 'pending').length
  const reviewedCount = flags.filter(f => f.status === 'reviewed').length

  return (
    <div className="fev-root">
      {/* Live banner */}
      {flags.some(f => f.status === 'pending') && (
        <div className="live-banner">
          <span className="live-dot" />
          <span>{pendingCount} flag{pendingCount !== 1 ? 's' : ''} need review</span>
        </div>
      )}

      {/* Controls row */}
      <div className="fev-controls">
        <div className="tab-bar">
          {TABS.map(t => (
            <button
              key={t.key}
              className={`tab-btn${tab === t.key ? ' on' : ''}`}
              onClick={() => setTab(t.key)}
            >
              {t.label}
              {t.key === 'pending'  && pendingCount  > 0 && <span className="tab-badge">{pendingCount}</span>}
              {t.key === 'reviewed' && reviewedCount > 0 && <span className="tab-badge muted">{reviewedCount}</span>}
            </button>
          ))}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          {lastRefresh && !loading && (
            <span className="fev-refresh-ts" style={{ marginTop: 0 }}>
              Updated {lastRefresh.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
            </span>
          )}
          <button
            className="btn-refresh"
            onClick={() => { setLoading(true); load() }}
            title="Refresh now"
            disabled={loading}
          >
            <span className={loading ? 'spin-icon' : ''}><IcRefresh /></span>
            Refresh
          </button>
        </div>
      </div>

      {/* Content */}
      {loading ? (
        Array.from({ length: 4 }, (_, i) => (
          <div key={i} className="fc-wrap skel-row">
            <span className="skel skel-flag-card" />
          </div>
        ))
      ) : error ? (
        <div className="empty-state">
          <span className="empty-ico"><IcFlag /></span>
          <p className="empty-hd">Could not load flagged events</p>
          <p className="empty-sub">Check your connection and refresh.</p>
          <button className="btn-retry" onClick={() => { setLoading(true); load() }}>Retry</button>
        </div>
      ) : filtered.length === 0 ? (
        <div key={tab} className="tab-fade empty-state">
          <span className="empty-ico"><IcCheck /></span>
          <p className="empty-hd">
            {tab === 'pending'  ? 'No pending flags right now'
           : tab === 'reviewed' ? 'No reviewed flags'
           : 'No open flags'}
          </p>
          <p className="empty-sub">This page refreshes automatically every 10 seconds.</p>
        </div>
      ) : (
        <div key={tab} className="tab-fade fev-list">
          {filtered.map(f => (
            <FlagCard key={f.id} flag={f} onReview={setReviewing} />
          ))}
        </div>
      )}

      <ReviewModal
        flag={reviewing}
        onClose={() => setReviewing(null)}
        onDone={handleReviewDone}
      />
    </div>
  )
}
