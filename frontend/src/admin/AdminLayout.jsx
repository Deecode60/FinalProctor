import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/axios'
import UserPopover from '../proctor/UserPopover'
import AdminOverview from './AdminOverview'
import AdminExams from './AdminExams'
import AdminProctors from './AdminProctors'
import AdminLive from './AdminLive'
import AdminFlags from './AdminFlags'
import AdminCourses from './AdminCourses'
import AdminStructure from './AdminStructure'
import AdminSettings from './AdminSettings'

const MOB_BP = 680

function initials(name = '') {
  return name.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase()
}

const PAGE_TITLES = {
  overview:  'Overview',
  exams:     'Exams',
  proctors:  'Proctors',
  live:      'Live Sessions',
  flags:     'Flag Analytics',
  courses:   'Courses',
  structure: 'Faculties & Departments',
  settings:  'Institution Settings',
}

const IcGrid = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>
const IcDoc  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
const IcUsers = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
const IcVideo = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2"/></svg>
const IcFlag = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>
const IcBook = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>
const IcTree = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="2" y="3" width="6" height="4" rx="1"/><line x1="5" y1="7" x2="5" y2="12"/><line x1="5" y1="12" x2="10" y2="12"/><rect x="10" y="10" width="6" height="4" rx="1"/><line x1="13" y1="14" x2="13" y2="19"/><rect x="10" y="17" width="6" height="4" rx="1"/></svg>
const IcSettings = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
const IcLogout = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>

export default function AdminLayout({ me, onMeUpdate }) {
  const navigate = useNavigate()
  const [page,      setPage]      = useState(() => sessionStorage.getItem('admin_page') ?? 'overview')
  const [collapsed, setCollapsed] = useState(false)
  const [mobOpen,   setMobOpen]   = useState(false)
  const [isMob,     setIsMob]     = useState(() => window.innerWidth <= MOB_BP)
  const [popOpen,   setPopOpen]   = useState(false)
  const [sessions,     setSessions]     = useState([])
  const [sessLoadErr,  setSessLoadErr]  = useState(false)

  const currentSession = sessions.find(s => s.is_current) ?? sessions[0] ?? null

  useEffect(() => {
    const onResize = () => {
      const mob = window.innerWidth <= MOB_BP
      setIsMob(mob)
      if (!mob) setMobOpen(false)
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  useEffect(() => {
    api.get('/institutions/academic-sessions/')
      .then(r => { setSessions(r.data?.results ?? r.data ?? []); setSessLoadErr(false) })
      .catch(() => setSessLoadErr(true))
  }, [])

  useEffect(() => {
    if (!popOpen) return
    const close = () => setPopOpen(false)
    window.addEventListener('click', close)
    return () => window.removeEventListener('click', close)
  }, [popOpen])

  function toggleSidebar() {
    if (isMob) setMobOpen(o => !o)
    else setCollapsed(c => !c)
  }

  function goTo(p) {
    setPage(p)
    sessionStorage.setItem('admin_page', p)
    if (isMob) setMobOpen(false)
  }

  async function doLogout() {
    try { await api.post('/accounts/logout/') } catch {}
    ;['tab_auth', 'admin_page', 'proctor_page', 'eh_session', 'eh_semester'].forEach(k => sessionStorage.removeItem(k))
    navigate('/login', { replace: true })
  }

  function onSessionChange(updatedSessions) {
    setSessions(updatedSessions)
  }

  const sbClass = [
    'sb',
    collapsed && !isMob ? 'collapsed' : '',
    isMob && mobOpen ? 'mob-open' : '',
  ].filter(Boolean).join(' ')

  const mainClass = `pr-main${collapsed && !isMob ? ' sb-collapsed' : ''}`

  function renderPage() {
    switch (page) {
      case 'overview':  return <AdminOverview  sessionId={currentSession?.id} sessionName={currentSession?.name} onGoTo={goTo} />
      case 'exams':     return <AdminExams     sessionId={currentSession?.id} sessionName={currentSession?.name} onGoToSettings={() => goTo('settings')} />
      case 'proctors':  return <AdminProctors  sessionId={currentSession?.id} />
      case 'live':      return <AdminLive      sessionId={currentSession?.id} sessionName={currentSession?.name} />
      case 'flags':     return <AdminFlags     sessionId={currentSession?.id} sessionName={currentSession?.name} />
      case 'courses':   return <AdminCourses   />
      case 'structure': return <AdminStructure />
      case 'settings':  return <AdminSettings  sessions={sessions} currentSessionId={currentSession?.id} onSessionChange={onSessionChange} me={me} onEditProfile={() => setPopOpen(true)} />
      default:          return null
    }
  }

  return (
    <div className="pr-root admin-root">
      {/* Sidebar */}
      <aside className={sbClass}>
        <div className="sb-brand">
          <a className="wordmark" href="#" onClick={e => e.preventDefault()}>
            <span className="wordmark-final">Final</span>
            <span className="wordmark-proctor">Proctor</span>
          </a>
        </div>

        <nav className="sb-nav">
          <div className="grp-lbl">Menu</div>
          <button className={`ni${page === 'overview' ? ' on' : ''}`} onClick={() => goTo('overview')}>
            <span className="ni-ic"><IcGrid /></span>
            <span className="ni-lbl">Overview</span>
          </button>
          <button className={`ni${page === 'exams' ? ' on' : ''}`} onClick={() => goTo('exams')}>
            <span className="ni-ic"><IcDoc /></span>
            <span className="ni-lbl">Exams</span>
          </button>
          <button className={`ni${page === 'proctors' ? ' on' : ''}`} onClick={() => goTo('proctors')}>
            <span className="ni-ic"><IcUsers /></span>
            <span className="ni-lbl">Proctors</span>
          </button>

          <div className="grp-lbl">Monitoring</div>
          <button className={`ni${page === 'live' ? ' on' : ''}`} onClick={() => goTo('live')}>
            <span className="ni-ic ni-flag-ic"><IcVideo /><span className="flag-dot" /></span>
            <span className="ni-lbl">Live Sessions</span>
          </button>
          <button className={`ni${page === 'flags' ? ' on' : ''}`} onClick={() => goTo('flags')}>
            <span className="ni-ic ni-flag-ic"><IcFlag /><span className="flag-dot" /></span>
            <span className="ni-lbl">Flag Analytics</span>
          </button>

          <div className="grp-lbl">Administration</div>
          <button className={`ni${page === 'courses' ? ' on' : ''}`} onClick={() => goTo('courses')}>
            <span className="ni-ic"><IcBook /></span>
            <span className="ni-lbl">Courses</span>
          </button>
          <button className={`ni${page === 'structure' ? ' on' : ''}`} onClick={() => goTo('structure')}>
            <span className="ni-ic"><IcTree /></span>
            <span className="ni-lbl">Faculties &amp; Depts</span>
          </button>
          <button className={`ni${page === 'settings' ? ' on' : ''}`} onClick={() => goTo('settings')}>
            <span className="ni-ic"><IcSettings /></span>
            <span className="ni-lbl">Settings</span>
          </button>
        </nav>

        <div className="sb-foot">
          <div className="u-card" onClick={e => { e.stopPropagation(); setPopOpen(o => !o) }}>
            <div className="u-av">
              {me?.avatar_url ? <img src={me.avatar_url} alt="" /> : initials(me?.name ?? '')}
            </div>
            <div className="u-meta">
              <span className="u-nm">{me?.name}</span>
              <span className="u-rl">Institution Admin</span>
            </div>
          </div>
          <button className="u-lo" title="Log out" onClick={doLogout}>
            <IcLogout />
          </button>
        </div>
      </aside>

      {/* Mobile backdrop */}
      {isMob && mobOpen && (
        <div className="pr-backdrop show" onClick={() => setMobOpen(false)} />
      )}

      {/* User popover */}
      <UserPopover
        open={popOpen}
        onClose={() => setPopOpen(false)}
        style={{ left: 8, bottom: 64 }}
        me={me}
        onMeUpdate={onMeUpdate}
        onLogout={doLogout}
      />

      {/* Main */}
      <main className={mainClass}>
        <div className="topbar">
          <button className={`hbg${isMob && mobOpen ? ' x' : ''}`} onClick={toggleSidebar}>
            <span /><span /><span />
          </button>
          <span className="tb-title">{PAGE_TITLES[page]}</span>
        </div>

        <div className="session-strip">
          <span className="ss-eyebrow">Current Session</span>
          {sessLoadErr
            ? <span className="ss-name" style={{ color: 'var(--er)', fontWeight: 600 }}>Could not load sessions</span>
            : <span className="ss-name">{currentSession?.name ?? 'No active session — go to Settings'}</span>
          }
          <button className="ss-manage" onClick={() => goTo('settings')}>Manage &rsaquo;</button>
        </div>

        <div className="cnt">
          <div key={page} className="page-slot active">
            {renderPage()}
          </div>
        </div>
      </main>
    </div>
  )
}
