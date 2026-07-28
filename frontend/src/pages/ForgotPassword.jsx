import { useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'

const IconMail  = () => <svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M22 7l-10 7L2 7"/></svg>
const IconArrow = () => <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
const IconKey   = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="7.5" cy="15.5" r="5.5"/>
    <path d="M21 2l-9.6 9.6M15.5 7.5l3 3"/>
  </svg>
)

export default function ForgotPassword() {
  const [email, setEmail]         = useState('')
  const [fieldError, setFieldError] = useState(null)
  const [loading, setLoading]     = useState(false)
  const [sent, setSent]           = useState(false)

  function handleChange(e) {
    setEmail(e.target.value)
    setFieldError(null)
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const trimmed = email.trim().toLowerCase()

    if (!trimmed) {
      setFieldError('Please enter your email address.')
      return
    }
    if (!trimmed.includes('@')) {
      setFieldError('Please enter a valid email address.')
      return
    }

    setLoading(true)
    setFieldError(null)

    try {
      await api.post('/accounts/password-reset/', { email: trimmed })
      setSent(true)
    } catch {
      // Always show the generic success message — never reveal if the email exists
      setSent(true)
    } finally {
      setLoading(false)
    }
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
            <h2 className="mb-headline">Reset your<br /><em>password</em></h2>
            <p className="mb-sub">Enter your account email and we will send a secure link to set a new password.</p>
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
              <div className="env-icon"><IconKey /></div>
            </div>

            <h1 className="brand-headline">Reset your<br /><em>password</em></h1>
            <p className="brand-sub">
              Enter the email address linked to your account. We will send you a secure link to create a new password.
            </p>

            <ul className="otp-steps">
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Enter your account email</strong> below and submit</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Open the link</strong> we send to your inbox</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Set a new password</strong> and log back in</div>
              </li>
            </ul>
          </div>

          <div className="brand-bottom" />
        </aside>

        <main className="auth-form-panel" style={{ alignItems: 'center' }}>
          <div className="form-inner" style={{ paddingTop: 0 }}>

            {sent ? (
              <div style={{ textAlign: 'center', padding: '8px 0 24px' }}>
                <div style={{
                  width: 64, height: 64, borderRadius: '50%',
                  background: 'rgba(74,114,255,0.1)', border: '1.5px solid rgba(74,114,255,0.25)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 24px',
                }}>
                  <svg width="28" height="28" viewBox="0 0 24 24" stroke="var(--accent)" fill="none" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="2" y="4" width="20" height="16" rx="2"/>
                    <path d="M22 7l-10 7L2 7"/>
                  </svg>
                </div>
                <h2 style={{ fontSize: 20, fontWeight: 600, color: 'var(--text)', letterSpacing: '-0.03em', marginBottom: 10 }}>
                  Check your inbox
                </h2>
                <p style={{ fontSize: 14, color: 'var(--text-2)', lineHeight: 1.7, marginBottom: 28 }}>
                  If <strong style={{ color: 'var(--text)' }}>{email.trim().toLowerCase()}</strong> is registered, a password reset link has been sent. Check your spam folder if you don't see it within a minute.
                </p>
                <p style={{ fontSize: 13, color: 'var(--text-3)' }}>
                  Link expires in 1 hour.
                </p>
              </div>
            ) : (
              <>
                <div className="form-header">
                  <h2 className="form-title">Reset your password</h2>
                  <p className="form-subtitle">Enter your account email and we will send a reset link.</p>
                </div>

                <form onSubmit={handleSubmit} noValidate>
                  <div className="field-group">
                    <div className="field">
                      <label className="field-label" htmlFor="email">Email address</label>
                      <div className="field-input-wrap">
                        <span className="field-icon"><IconMail /></span>
                        <input
                          id="email"
                          name="email"
                          type="email"
                          placeholder="you@institution.edu"
                          autoComplete="email"
                          autoFocus
                          value={email}
                          onChange={handleChange}
                          className={fieldError ? 'input-error' : ''}
                        />
                      </div>
                      {fieldError && <span className="field-error">{fieldError}</span>}
                    </div>
                  </div>

                  <button type="submit" className="btn-primary" disabled={loading}>
                    {loading
                      ? <span className="spinner" />
                      : <><span>Send reset link</span><IconArrow /></>
                    }
                  </button>
                </form>
              </>
            )}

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
