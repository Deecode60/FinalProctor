import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'

const IconMail   = () => <svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M22 7l-10 7L2 7"/></svg>
const IconLock   = () => <svg viewBox="0 0 24 24"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
const IconEye    = () => <svg viewBox="0 0 24 24"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>
const IconEyeOff = () => <svg viewBox="0 0 24 24"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
const IconArrow  = () => <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
const IconShield = () => <svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>

export default function Login() {
  const navigate = useNavigate()

  const [form, setForm]         = useState({ email: '', password: '' })
  const [errors, setErrors]     = useState({})
  const [showPw, setShowPw]     = useState(false)
  const [loading, setLoading]   = useState(false)
  const [apiError, setApiError] = useState(null)
  const [copied, setCopied]     = useState(false)

  function copyEmail() {
    navigator.clipboard.writeText('support@finalproctor.io').then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  function handleChange(e) {
    const { name, value } = e.target
    setForm(prev => ({ ...prev, [name]: value }))
    setErrors(prev => ({ ...prev, [name]: '' }))
    setApiError(null)
  }

  function validate() {
    const errs = {}
    if (!form.email.includes('@'))  errs.email    = 'Please enter a valid email address.'
    if (!form.password)             errs.password = 'Please enter your password.'
    return errs
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const errs = validate()
    if (Object.keys(errs).length) { setErrors(errs); return }

    setLoading(true)
    setApiError(null)

    try {
      await api.post('/accounts/login/', {
        email:    form.email.trim().toLowerCase(),
        password: form.password,
      })
      // Tokens are set as HttpOnly cookies; now resolve role for routing
      const meRes = await api.get('/accounts/me/')
      const role  = meRes.data?.role
      sessionStorage.setItem('tab_auth', '1')
      if (role === 'institution_admin') {
        navigate('/dashboard/admin', { replace: true })
      } else {
        navigate('/dashboard/proctor', { replace: true })
      }
    } catch (err) {
      const data = err.response?.data
      const code = data?.error?.code

      // Unverified account — redirect to OTP page (backend has already resent the code)
      if (code === 'email_not_verified') {
        sessionStorage.setItem('verify_email', form.email.trim().toLowerCase())
        navigate('/verify-email')
        return
      }

      setApiError(
        data?.error?.message ||
        data?.detail ||
        'Invalid email or password.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">

      {/* Mobile brand block */}
      <div className="mobile-brand-wrap">
        <div className="mobile-brand-inner">
          <div className="mobile-brand-content">
            <div className="mb-top">
              <a href="/" className="wordmark">
                <span className="wordmark-final">Final</span>
                <span className="wordmark-proctor">Proctor</span>
              </a>
              <span style={{ fontSize: 10, fontWeight: 700, color: 'rgba(139,149,176,0.7)', letterSpacing: '.08em', textTransform: 'uppercase' }}>Proctor portal</span>
            </div>
            <h2 className="mb-headline">Secure exam proctoring<br />built for <em>institutions</em></h2>
            <p className="mb-sub">Monitor live sessions and keep your institution's assessments fair at any scale.</p>
            <div className="step-pills">
              <div className="feature-pill"><span className="pill-dot" /><span className="pill-text">Real-time monitoring</span></div>
              <div className="feature-pill"><span className="pill-dot" /><span className="pill-text">AI flag detection</span></div>
              <div className="feature-pill"><span className="pill-dot" /><span className="pill-text">LTI 1.3 certified</span></div>
            </div>
          </div>
        </div>
      </div>

      {/* Curve separator */}
      <div className="brand-curve">
        <svg viewBox="0 0 1440 28" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
          <path d="M0 0 Q720 28 1440 0 L1440 0 L0 0 Z" fill="#0C1020" />
          <path d="M0 0 Q720 28 1440 0" fill="none" stroke="rgba(74,114,255,0.08)" strokeWidth="1" />
        </svg>
      </div>

      <div className="auth-split">

        {/* Desktop brand panel */}
        <aside className="auth-brand">
          <div className="brand-top">
            <a href="/" className="wordmark">
              <span className="wordmark-final">Final</span>
              <span className="wordmark-proctor">Proctor</span>
            </a>
          </div>

          <div className="brand-middle">
            <h1 className="brand-headline">
              Secure exam proctoring,<br />built for <em>institutions</em>
            </h1>
            <p className="brand-sub">
              Monitor live exam sessions, review AI-flagged events, and keep assessments fair across your institution.
            </p>
            <div className="stat-grid">
              <div className="stat-card">
                <div className="stat-value"><span className="stat-accent">99.8%</span></div>
                <div className="stat-label">Uptime across all monitored sessions</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">&lt;1s</div>
                <div className="stat-label">Average AI flag detection latency</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">LTI 1.3</div>
                <div className="stat-label">Fully certified integration standard</div>
              </div>
              <div className="stat-card">
                <div className="stat-value"><span className="stat-accent">E2E</span></div>
                <div className="stat-label">End-to-end encrypted session data</div>
              </div>
            </div>
          </div>

          <div className="brand-bottom">
            <div className="security-note">
              <div className="security-icon"><IconShield /></div>
              <p className="security-text">
                <strong>Institutional-grade security</strong>
                Sessions are encrypted end-to-end. No student data is stored beyond the active proctoring window.
              </p>
            </div>
          </div>
        </aside>

        {/* Form panel — vertically centered since it's short */}
        <main className="auth-form-panel" style={{ alignItems: 'center' }}>
          <div className="form-inner" style={{ paddingTop: 0 }}>

            <div className="form-header">
              <h2 className="form-title">Log in to FinalProctor</h2>
              <p className="form-subtitle">Enter your credentials to access the proctor dashboard.</p>
            </div>

            {apiError && <div className="alert alert-error">{apiError}</div>}

            <form onSubmit={handleSubmit} noValidate>
              <div className="field-group">

                <div className="field">
                  <label className="field-label" htmlFor="email">Email address</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconMail /></span>
                    <input
                      id="email" name="email" type="email"
                      placeholder="you@institution.edu"
                      autoComplete="email"
                      value={form.email}
                      onChange={handleChange}
                      className={errors.email ? 'input-error' : ''}
                    />
                  </div>
                  {errors.email && <span className="field-error">{errors.email}</span>}
                </div>

                <div className="field">
                  <div className="field-row-label">
                    <label className="field-label" htmlFor="password">Password</label>
                    <Link to="/forgot-password" className="forgot-link">Forgot password?</Link>
                  </div>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconLock /></span>
                    <input
                      id="password" name="password"
                      type={showPw ? 'text' : 'password'}
                      placeholder="Your password"
                      autoComplete="current-password"
                      value={form.password}
                      onChange={handleChange}
                      className={errors.password ? 'input-error' : ''}
                    />
                    <button type="button" className="pw-toggle" onClick={() => setShowPw(p => !p)} aria-label="Toggle password">
                      {showPw ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                  {errors.password && <span className="field-error">{errors.password}</span>}
                </div>

              </div>

              <button type="submit" className="btn-primary" disabled={loading}>
                {loading ? <span className="spinner" /> : <><span>Log in</span><IconArrow /></>}
              </button>
            </form>

            <div className="trust-strip">
              <div className="trust-item">
                <div className="trust-value">99.8%</div>
                <div className="trust-label">Uptime</div>
              </div>
              <div className="trust-item">
                <div className="trust-value">&lt;1s</div>
                <div className="trust-label">Latency</div>
              </div>
              <div className="trust-item">
                <div className="trust-value">LTI 1.3</div>
                <div className="trust-label">Certified</div>
              </div>
            </div>

            <div className="form-footer">
              <p>New proctor? <Link to="/register">Create your account</Link></p>
              <div className="footer-divider" />
              <p>
                Institution admin? Email us at{' '}
                <button type="button" onClick={copyEmail} title="Click to copy" style={{
                  background: 'none', border: 'none', padding: 0, cursor: 'pointer',
                  color: copied ? 'var(--success)' : 'var(--accent)',
                  font: 'inherit', fontSize: 13, fontWeight: 500, transition: 'color 0.2s',
                }}>
                  {copied ? 'Copied!' : 'support@finalproctor.io'}
                </button>
              </p>
            </div>

          </div>
        </main>

      </div>
    </div>
  )
}
