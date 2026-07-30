import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import useFlagCount from '../hooks/useFlagCount'
import useExamCount from '../hooks/useExamCount'
import UserPopover from './UserPopover'
import api from '../api/axios'

const SB_FULL = 248
const SB_SM   = 64
const MOB_BP  = 680

const IcGrid   = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="3" width="7" height="7" rx="1.5"/>
    <rect x="14" y="3" width="7" height="7" rx="1.5"/>
    <rect x="3" y="14" width="7" height="7" rx="1.5"/>
    <rect x="14" y="14" width="7" height="7" rx="1.5"/>
  </svg>
)
const IcCal    = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2"/>
    <path d="M16 2v4M8 2v4M3 10h18"/>
  </svg>
)
const IcFlag   = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
    <line x1="12" y1="9" x2="12" y2="13"/>
    <line x1="12" y1="17" x2="12.01" y2="17"/>
  </svg>
)
const IcHistory = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="1 4 1 10 7 10"/>
    <path d="M3.51 15a9 9 0 1 0 .49-4.95"/>
    <polyline points="12 7 12 12 15 15"/>
  </svg>
)
const IcLogout = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
    <polyline points="16 17 21 12 16 7"/>
    <line x1="21" y1="12" x2="9" y2="12"/>
  </svg>
)

function initials(name = '') {
  return name.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase()
}

const PAGE_TITLES = {
  overview:       'Overview',
  exams:          'My Exams',
  'exam-history': 'Exam History',
  'exam-detail':  'Exam Detail',
  flags:          'Flagged Events',
}

export default function ProctorLayout({ me, onMeUpdate, page, setPage, examLabel, children }) {
  const navigate = useNavigate()

  const [collapsed,   setCollapsed]   = useState(false)
  const [mobileOpen,  setMobileOpen]  = useState(false)
  const [isMob,       setIsMob]       = useState(() => window.innerWidth <= MOB_BP)
  const [popOpen,     setPopOpen]     = useState(false)
  const [popStyle,    setPopStyle]    = useState({})

  const footRef  = useRef(null)
  const badgeRef = useRef(null)
  const dotRef   = useRef(null)
  const prevFlag = useRef(null)

  const flagCount = useFlagCount()
  const examCount = useExamCount()

  /* Track mobile breakpoint reactively */
  useEffect(() => {
    const onResize = () => {
      const mob = window.innerWidth <= MOB_BP
      setIsMob(mob)
      if (!mob) setMobileOpen(false)
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  /* Sidebar toggle */
  function toggleSidebar() {
    if (isMob) setMobileOpen(o => !o)
    else        setCollapsed(c => !c)
  }

  /* Animate flag badge when count changes */
  useEffect(() => {
    if (flagCount === null) return
    const badge = badgeRef.current
    const dot   = dotRef.current

    if (flagCount === 0) {
      if (badge) badge.style.display = 'none'
      if (dot)   dot.classList.add('gone')
    } else {
      if (badge) {
        badge.style.display = ''
        badge.textContent   = flagCount
        if (prevFlag.current !== null && prevFlag.current !== flagCount) {
          badge.classList.remove('pop')
          void badge.offsetWidth
          badge.classList.add('pop')
        }
      }
      if (dot) dot.classList.remove('gone')
    }
    prevFlag.current = flagCount
  }, [flagCount])

  /* User popover open */
  function openPopover(e) {
    e.stopPropagation()
    const foot = footRef.current
    if (!foot) return
    const r = foot.getBoundingClientRect()
    setPopStyle({
      left:   r.left,
      bottom: window.innerHeight - r.top + 8,
      width:  Math.max(r.width - 0, 220),
    })
    setPopOpen(o => !o)
  }

  /* Click-outside to close popover */
  useEffect(() => {
    const close = () => setPopOpen(false)
    if (popOpen) document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [popOpen])

  function handleLogout() {
    // Clear session and navigate immediately — don't wait for the API round-trip
    sessionStorage.removeItem('tab_auth')
    sessionStorage.removeItem('proctor_page')
    sessionStorage.removeItem('eh_session')
    sessionStorage.removeItem('eh_semester')
    navigate('/login', { replace: true })
    // Fire logout in the background to invalidate the server-side token
    api.post('/accounts/logout/').catch(() => {})
  }

  function navTo(key) {
    setPage(key)
    if (isMob) setMobileOpen(false)
  }

  /* Computed sidebar + main dimensions */
  const sbWidth = isMob ? SB_FULL : (collapsed ? SB_SM : SB_FULL)
  const mainML  = isMob ? 0 : sbWidth

  const sbClass = [
    'sb',
    !isMob && collapsed ? 'collapsed' : '',
    isMob && !mobileOpen ? 'sb-hidden' : '',
  ].filter(Boolean).join(' ')

  /* Inline style: only set explicit width on desktop (mobile uses CSS) */
  const sbStyle = isMob
    ? {}
    : { width: sbWidth }

  const title = page === 'exam-detail'
    ? (examLabel ?? 'Exam Detail')
    : (PAGE_TITLES[page] ?? 'Overview')

  return (
    <div className="pr-root">

      {/* Mobile backdrop */}
      <div
        className={`pr-backdrop${isMob && mobileOpen ? ' show' : ''}`}
        onClick={() => setMobileOpen(false)}
      />

      {/* Sidebar */}
      <aside className={sbClass} style={sbStyle}>
        {/* Brand */}
        <div className="sb-brand">
          <span className="wordmark">
            <span className="wordmark-final">Final</span>
            <span className="wordmark-proctor">Proctor</span>
          </span>
        </div>

        {/* Nav */}
        <nav className="sb-nav">
          <div className="grp-lbl">Menu</div>

          <button
            className={`ni${page === 'overview' ? ' on' : ''}`}
            onClick={() => navTo('overview')}
            title={collapsed ? 'Overview' : undefined}
          >
            <span className="ni-ic"><IcGrid /></span>
            <span className="ni-lbl">Overview</span>
          </button>

          <button
            className={`ni${page === 'exams' || page === 'exam-detail' ? ' on' : ''}`}
            onClick={() => navTo('exams')}
            title={collapsed ? 'My Exams' : undefined}
          >
            <span className="ni-ic"><IcCal /></span>
            <span className="ni-lbl">My Exams</span>
            {examCount > 0 && <span className="exam-cnt">{examCount}</span>}
          </button>

          <button
            className={`ni${page === 'exam-history' ? ' on' : ''}`}
            onClick={() => navTo('exam-history')}
            title={collapsed ? 'Exam History' : undefined}
          >
            <span className="ni-ic"><IcHistory /></span>
            <span className="ni-lbl">Exam History</span>
          </button>

          <div className="grp-lbl">Review</div>

          <button
            className={`ni${page === 'flags' ? ' on' : ''}`}
            onClick={() => navTo('flags')}
            title={collapsed ? 'Flagged Events' : undefined}
          >
            <span className="ni-ic ni-flag-ic">
              <IcFlag />
              <span className="flag-dot" ref={dotRef} />
            </span>
            <span className="ni-lbl">Flagged Events</span>
            <span
              className="flag-cnt"
              ref={badgeRef}
              style={{ display: flagCount ? '' : 'none' }}
            >
              {flagCount || ''}
            </span>
          </button>
        </nav>

        {/* Footer — user card */}
        <div className="sb-foot" ref={footRef}>
          <div className="u-card" onClick={openPopover} role="button" tabIndex={0}>
            <div className="u-av">
              {me?.avatar_url
                ? <img src={me.avatar_url} alt="" />
                : initials(me?.name ?? '')}
            </div>
            <div className="u-meta">
              <span className="u-nm">{me?.name ?? ''}</span>
              <span className="u-rl">Proctor</span>
            </div>
          </div>
          <button className="u-lo" title="Log out" onClick={handleLogout}>
            <IcLogout />
          </button>
        </div>
      </aside>

      {/* Main content area */}
      <div
        className="pr-main"
        style={{ marginLeft: mainML, transition: `margin-left var(--dur) var(--ease)` }}
      >
        <div className="topbar">
          <button
            className={`hbg${isMob && mobileOpen ? ' x' : ''}`}
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
          >
            <span /><span /><span />
          </button>
          <span className="tb-title">{title}</span>
        </div>
        <div className="cnt">
          {children}
        </div>
      </div>

      {/* User popover + sheets (controlled) */}
      <UserPopover
        open={popOpen}
        onClose={() => setPopOpen(false)}
        style={popStyle}
        me={me}
        onMeUpdate={onMeUpdate}
        onLogout={handleLogout}
      />
    </div>
  )
}
