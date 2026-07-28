import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'
import PasswordChecklist from '../components/PasswordChecklist'

const IconLock   = () => <svg viewBox="0 0 24 24"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
const IconEye    = () => <svg viewBox="0 0 24 24"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>
const IconEyeOff = () => <svg viewBox="0 0 24 24"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
const IconArrow  = () => <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
const IconShield = () => <svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>

export default function ResetPassword() {
  const navigate        = useNavigate()
  const [params]        = useSearchParams()
  const token           = params.get('token') || ''

  const [form, setForm]           = useState({ new_password: '', confirm_password: '' })
  const [showPw, setShowPw]       = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [errors, setErrors]       = useState({})
  const [apiError, setApiError]   = useState(null)
  const [loading, setLoading]     = useState(false)
  const [done, setDone]           = useState(false)

  function handleChange(e) {
    const { name, value } = e.target
    setForm(prev => ({ ...prev, [name]: value }))
    setErrors(prev => ({ ...prev, [name]: '' }))
    setApiError(null)
  }

  function validate() {
    const errs = {}
    if (form.new_password.length < 8)
      errs.new_password = 'Password must be at least 8 characters.'
    if (!form.confirm_password)
      errs.confirm_password = 'Please confirm your new password.'
    else if (form.new_password !== form.confirm_password)
      errs.confirm_password = 'Passwords do not match.'
    return errs
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const errs = validate()
    if (Object.keys(errs).length) { setErrors(errs); return }

    setLoading(true)
    setApiError(null)

    try {
      await api.post('/accounts/password-reset/confirm/', {
        token,
        new_password:     form.new_password,
        confirm_password: form.confirm_password,
      })
      setDone(true)
      setTimeout(() => navigate('/login', { replace: true }), 2000)
    } catch (err) {
      const fields = err.response?.data?.error?.fields
      if (fields?.new_password) {
        setErrors(prev => ({ ...prev, new_password: fields.new_password }))
      } else if (fields?.confirm_password) {
        setErrors(prev => ({ ...prev, confirm_password: fields.confirm_password }))
      } else {
        setApiError(
          fields?.detail ||
          err.response?.data?.error?.message ||
          'Something went wrong. Please request a new reset link.'
        )
      }
    } finally {
      setLoading(false)
    }
  }

  // No token in URL
  if (!token) {
    return (
      <div className="auth-page" style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center', padding: '48px 24px', maxWidth: 360 }}>
          <h2 style={{ fontSize: 20, fontWeight: 600, color: 'var(--brand-text)', marginBottom: 12 }}>Invalid reset link</h2>
          <p style={{ fontSize: 14, color: 'var(--brand-text-2)', lineHeight: 1.7, marginBottom: 24 }}>
            This link is missing a reset token. Please use the link from your email or request a new one.
          </p>
          <Link to="/forgot-password" className="btn-primary" style={{ display: 'inline-flex', textDecoration: 'none' }}>
            Request a new link
          </Link>
        </div>
      </div>
    )
  }

  if (done) {
    return (
      <div className="auth-page" style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center', padding: '48px 24px', maxWidth: 340 }}>
          <div style={{
            width: 64, height: 64, borderRadius: '50%',
            background: 'rgba(16,185,129,0.1)', border: '1.5px solid rgba(16,185,129,0.3)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 24px',
          }}>
            <svg width="28" height="28" viewBox="0 0 24 24" stroke="#10B981" fill="none" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="20 6 9 17 4 12" />
            </svg>
          </div>
          <h2 style={{ fontSize: 22, fontWeight: 600, color: 'var(--brand-text)', letterSpacing: '-0.03em', marginBottom: 8 }}>
            Password updated
          </h2>
          <p style={{ fontSize: 14, color: 'var(--brand-text-2)', lineHeight: 1.6 }}>
            Your password has been reset. Redirecting you to log in...
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="auth-page">

      <div className="mobile-brand-wrap">
        <div className="mobile-brand-inner">
          <div className="mobile-brand-content">
            <div className="mb-top">
              <a href="/" className="wordmark">
                <span className="wordmark-final">Final</span>
                <span className="wordmark-proctor">Proctor</span>
              </a>
            </div>
            <h2 className="mb-headline">Set a new<br /><em>password</em></h2>
            <p className="mb-sub">Choose a strong password for your account. You will be redirected to log in once it is saved.</p>
          </div>
        </div>
      </div>

      <div className="brand-curve">
        <svg viewBox="0 0 1440 28" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
          <path d="M0 0 Q720 28 1440 0 L1440 0 L0 0 Z" fill="#0C1020" />
          <path d="M0 0 Q720 28 1440 0" fill="none" stroke="rgba(74,114,255,0.08)" strokeWidth="1" />
        </svg>
      </div>

      <div className="auth-split">

        <aside className="auth-brand">
          <div className="brand-top">
            <a href="/" className="wordmark">
              <span className="wordmark-final">Final</span>
              <span className="wordmark-proctor">Proctor</span>
            </a>
          </div>

          <div className="brand-middle">
            <div className="env-wrap">
              <div className="env-glow" />
              <div className="env-ring" />
              <div className="env-icon"><IconShield /></div>
            </div>

            <h1 className="brand-headline">Set a new<br /><em>password</em></h1>
            <p className="brand-sub">
              Choose a strong password you haven't used before. Your previous sessions will be signed out for security.
            </p>

            <ul className="otp-steps">
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Choose a strong password.</strong> At least 8 characters with uppercase, lowercase, and a symbol</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Confirm your new password</strong> to avoid typos</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>You will be redirected</strong> to the login page to sign in with your new password</div>
              </li>
            </ul>
          </div>

          <div className="brand-bottom" />
        </aside>

        <main className="auth-form-panel" style={{ alignItems: 'center' }}>
          <div className="form-inner" style={{ paddingTop: 0 }}>

            <div className="form-header">
              <h2 className="form-title">Set a new password</h2>
              <p className="form-subtitle">Choose a password you haven't used before.</p>
            </div>

            {apiError && <div className="alert alert-error">{apiError}</div>}

            <form onSubmit={handleSubmit} noValidate>
              <div className="field-group">

                <div className="field">
                  <label className="field-label" htmlFor="new_password">New password</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconLock /></span>
                    <input
                      id="new_password"
                      name="new_password"
                      type={showPw ? 'text' : 'password'}
                      placeholder="Minimum 8 characters"
                      autoComplete="new-password"
                      autoFocus
                      value={form.new_password}
                      onChange={handleChange}
                      className={errors.new_password ? 'input-error' : ''}
                    />
                    <button type="button" className="pw-toggle" onClick={() => setShowPw(p => !p)} aria-label="Toggle password">
                      {showPw ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                  <PasswordChecklist password={form.new_password} />
                  {errors.new_password && <span className="field-error">{errors.new_password}</span>}
                </div>

                <div className="field">
                  <label className="field-label" htmlFor="confirm_password">Confirm password</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconLock /></span>
                    <input
                      id="confirm_password"
                      name="confirm_password"
                      type={showConfirm ? 'text' : 'password'}
                      placeholder="Re-enter your new password"
                      autoComplete="new-password"
                      value={form.confirm_password}
                      onChange={handleChange}
                      className={errors.confirm_password ? 'input-error' : ''}
                    />
                    <button type="button" className="pw-toggle" onClick={() => setShowConfirm(p => !p)} aria-label="Toggle confirm password">
                      {showConfirm ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                  {errors.confirm_password && <span className="field-error">{errors.confirm_password}</span>}
                </div>

              </div>

              <button type="submit" className="btn-primary" disabled={loading}>
                {loading
                  ? <span className="spinner" />
                  : <><span>Save new password</span><IconArrow /></>
                }
              </button>
            </form>

            <div className="form-footer">
              <Link to="/login" className="back-link">
                <svg viewBox="0 0 24 24"><path d="M19 12H5M12 19l-7-7 7-7" /></svg>
                Back to login
              </Link>
            </div>

          </div>
        </main>

      </div>
    </div>
  )
}
