import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'

const IconMail  = () => <svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M22 7l-10 7L2 7"/></svg>
const IconArrow = () => <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7"/></svg>

export default function ChangeEmail() {
  const navigate  = useNavigate()
  const oldEmail  = sessionStorage.getItem('verify_email') || ''

  // Guard: if there's no email in session, this page has no context — send to register
  useEffect(() => {
    if (!oldEmail) navigate('/register', { replace: true })
  }, [])

  const [newEmail, setNewEmail] = useState('')
  const [error, setError]       = useState(null)
  const [fieldError, setFieldError] = useState(null)
  const [loading, setLoading]   = useState(false)

  function handleChange(e) {
    setNewEmail(e.target.value)
    setError(null)
    setFieldError(null)
  }

  async function handleSubmit(e) {
    e.preventDefault()

    const trimmed = newEmail.trim().toLowerCase()

    if (!trimmed) {
      setFieldError('Please enter your new email address.')
      return
    }
    if (!trimmed.includes('@')) {
      setFieldError('Please enter a valid email address.')
      return
    }
    if (trimmed === oldEmail) {
      setFieldError('This is the same as your current email. Please enter a different address.')
      return
    }

    setLoading(true)
    setError(null)
    setFieldError(null)

    try {
      const res = await api.post('/accounts/change-unverified-email/', {
        old_email: oldEmail,
        new_email: trimmed,
      })
      sessionStorage.setItem('verify_email', trimmed)
      navigate('/verify-email', { replace: true })
    } catch (err) {
      const fields = err.response?.data?.error?.fields
      if (fields?.new_email) {
        setFieldError(fields.new_email)
      } else if (fields?.detail) {
        setError(fields.detail)
      } else {
        setError(err.response?.data?.error?.message || 'Something went wrong. Please try again.')
      }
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
              <span style={{ fontSize: 10, fontWeight: 700, color: 'rgba(139,149,176,0.7)', letterSpacing: '.08em', textTransform: 'uppercase' }}>Step 2 of 3</span>
            </div>
            <h2 className="mb-headline">Update your<br /><em>email address</em></h2>
            <p className="mb-sub">Enter the correct email for your institution account. A new verification code will be sent immediately.</p>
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
            <div className="env-wrap">
              <div className="env-glow" />
              <div className="env-ring" />
              <div className="env-icon">
                <svg viewBox="0 0 24 24">
                  <rect x="2" y="4" width="20" height="16" rx="2"/>
                  <path d="M22 7l-10 7L2 7"/>
                </svg>
              </div>
            </div>

            <h1 className="brand-headline">Update your<br /><em>email address</em></h1>
            <p className="brand-sub">
              Enter the correct email address for your institution account. A new 6-digit code will be sent there immediately.
            </p>

            <ul className="otp-steps">
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Enter your correct email</strong> using your institution domain</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Click "Update email and resend"</strong> to get a fresh code</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Check your new inbox</strong> and enter the code to verify</div>
              </li>
            </ul>
          </div>

          <div className="brand-bottom">
            <div className="progress-steps">
              <div className="ps-item">
                <div className="ps-dot done">&#10003;</div>
                <span className="ps-label done">Details</span>
              </div>
              <div className="ps-connector done" />
              <div className="ps-item">
                <div className="ps-dot active">2</div>
                <span className="ps-label active">Verify</span>
              </div>
              <div className="ps-connector" />
              <div className="ps-item">
                <div className="ps-dot pending">3</div>
                <span className="ps-label">Access</span>
              </div>
            </div>
          </div>
        </aside>

        {/* Form panel */}
        <main className="auth-form-panel" style={{ alignItems: 'center' }}>
          <div className="form-inner" style={{ paddingTop: 0 }}>

            <div className="form-header">
              <h2 className="form-title">Update your email address</h2>
              <p className="form-subtitle">Enter the correct email address for your institution account.</p>
            </div>

            {error && <div className="alert alert-error">{error}</div>}

            <form onSubmit={handleSubmit} noValidate>
              <div className="field-group">
                <div className="field">
                  <label className="field-label" htmlFor="new-email">New email address</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconMail /></span>
                    <input
                      id="new-email"
                      name="new_email"
                      type="email"
                      placeholder="you@institution.edu"
                      autoComplete="email"
                      autoFocus
                      value={newEmail}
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
                  : <><span>Update email and resend</span><IconArrow /></>
                }
              </button>
            </form>

            <div className="form-footer">
              <Link to="/verify-email" className="back-link">
                <svg viewBox="0 0 24 24"><path d="M19 12H5M12 19l-7-7 7-7" /></svg>
                Back to verification
              </Link>
            </div>

          </div>
        </main>

      </div>
    </div>
  )
}
