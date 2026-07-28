import { useState, useEffect, useRef } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'

const OTP_LENGTH      = 6
const EXPIRY_SECONDS  = 900   // 15 minutes
const RESEND_COOLDOWN = 30    // seconds

function formatTime(s) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}


export default function VerifyEmail() {
  const navigate = useNavigate()
  const email    = sessionStorage.getItem('verify_email') || ''

  // Redirect away if we have no email to verify
  useEffect(() => {
    if (!email) navigate('/register', { replace: true })
  }, [])

  const [digits, setDigits]         = useState(Array(OTP_LENGTH).fill(''))
  const [focused, setFocused]       = useState(0)
  const [timeLeft, setTimeLeft]     = useState(EXPIRY_SECONDS)
  const [cooldown, setCooldown]     = useState(RESEND_COOLDOWN)
  const [loading, setLoading]       = useState(false)
  const [resending, setResending]   = useState(false)
  const [apiError, setApiError]     = useState(null)
  const [verified, setVerified]     = useState(false)

  const inputRefs = useRef([])

  // OTP expiry countdown
  useEffect(() => {
    if (timeLeft <= 0) return
    const t = setInterval(() => setTimeLeft(s => s - 1), 1000)
    return () => clearInterval(t)
  }, [timeLeft])

  // Resend cooldown
  useEffect(() => {
    if (cooldown <= 0) return
    const t = setInterval(() => setCooldown(s => s - 1), 1000)
    return () => clearInterval(t)
  }, [cooldown])

  // ── OTP input handlers ────────────────────────────────────────────────────

  function handleChange(index, e) {
    const digit = e.target.value.replace(/\D/g, '').slice(-1)
    const next  = [...digits]
    next[index] = digit
    setDigits(next)
    setApiError(null)

    if (digit && index < OTP_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus()
    }
  }

  function handleKeyDown(index, e) {
    if (e.key === 'Backspace') {
      e.preventDefault()
      if (digits[index]) {
        const next = [...digits]; next[index] = ''; setDigits(next)
      } else if (index > 0) {
        const next = [...digits]; next[index - 1] = ''; setDigits(next)
        inputRefs.current[index - 1]?.focus()
      }
    } else if (e.key === 'ArrowLeft' && index > 0) {
      inputRefs.current[index - 1]?.focus()
    } else if (e.key === 'ArrowRight' && index < OTP_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus()
    }
  }

  function handlePaste(e) {
    e.preventDefault()
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, OTP_LENGTH)
    if (!pasted) return
    const next = Array(OTP_LENGTH).fill('')
    pasted.split('').forEach((d, i) => { next[i] = d })
    setDigits(next)
    const jumpTo = Math.min(pasted.length, OTP_LENGTH - 1)
    inputRefs.current[jumpTo]?.focus()
  }

  // ── Submit ────────────────────────────────────────────────────────────────

  async function handleSubmit(e) {
    e.preventDefault()
    const otp = digits.join('')
    if (otp.length < OTP_LENGTH) {
      setApiError('Please enter all 6 digits of the verification code.')
      return
    }

    setLoading(true)
    setApiError(null)

    try {
      await api.post('/accounts/verify-email/', { email, otp })
      setVerified(true)
      sessionStorage.removeItem('verify_email')
      setTimeout(() => navigate('/login'), 1800)
    } catch (err) {
      const data = err.response?.data
      setApiError(
        data?.error?.message ||
        data?.detail ||
        'Invalid code. Please check and try again.'
      )
      // Shake the boxes on error
      setDigits(Array(OTP_LENGTH).fill(''))
      inputRefs.current[0]?.focus()
    } finally {
      setLoading(false)
    }
  }

  // ── Resend ────────────────────────────────────────────────────────────────

  async function handleResend() {
    if (cooldown > 0 || resending) return
    setResending(true)
    setApiError(null)

    try {
      await api.post('/accounts/resend-otp/', { email })
      setCooldown(RESEND_COOLDOWN)
      setTimeLeft(EXPIRY_SECONDS)
      setDigits(Array(OTP_LENGTH).fill(''))
      inputRefs.current[0]?.focus()
    } catch (err) {
      const data = err.response?.data
      setApiError(
        data?.error?.message ||
        data?.detail ||
        'Could not resend. Please try again in a moment.'
      )
    } finally {
      setResending(false)
    }
  }

  // ── Success state ─────────────────────────────────────────────────────────

  if (verified) {
    return (
      <div className="auth-page" style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center', padding: '48px 24px', maxWidth: 340 }}>
          <div style={{
            width: 64, height: 64, borderRadius: '50%',
            background: 'rgba(16,185,129,0.1)', border: '1.5px solid rgba(16,185,129,0.3)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 22px',
          }}>
            <svg width="28" height="28" viewBox="0 0 24 24" stroke="#10B981" fill="none" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="20 6 9 17 4 12" />
            </svg>
          </div>
          <h2 style={{ fontSize: 22, fontWeight: 600, color: 'var(--brand-text)', letterSpacing: '-0.03em', marginBottom: 8 }}>Email verified</h2>
          <p style={{ fontSize: 14, color: 'var(--brand-text-2)', lineHeight: 1.6 }}>Redirecting you to log in...</p>
        </div>
      </div>
    )
  }

  const isExpired = timeLeft <= 0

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
            <h2 className="mb-headline">Almost there. Check<br />your <em>inbox</em></h2>
            <p className="mb-sub">A 6-digit code has been sent to your email. Enter it below to verify your account.</p>
            <div className="step-pills">
              <div className="step-pill">
                <span className="pill-num done">&#10003;</span>
                <span className="pill-label">Details filled</span>
              </div>
              <div className="step-pill active">
                <span className="pill-num">2</span>
                <span className="pill-label" style={{ color: 'var(--brand-text)', fontWeight: 500 }}>Verify email</span>
              </div>
              <div className="step-pill" style={{ opacity: 0.5 }}>
                <span className="pill-num">3</span>
                <span className="pill-label">Start proctoring</span>
              </div>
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
            <div className="env-wrap">
              <div className="env-glow" />
              <div className="env-ring" />
              <div className="env-icon">
                <svg viewBox="0 0 24 24">
                  <rect x="2" y="4" width="20" height="16" rx="2" />
                  <path d="M22 7l-10 7L2 7" />
                </svg>
              </div>
            </div>

            <h1 className="brand-headline">Almost there. Check<br />your <em>inbox</em></h1>
            <p className="brand-sub">A 6-digit verification code has been sent to your email address. It expires in 15 minutes.</p>

            <ul className="otp-steps">
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Open your inbox</strong> and find the email from FinalProctor</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Copy the 6-digit code</strong> and enter it in the form</div>
              </li>
              <li className="otp-step">
                <div className="otp-step-dot" />
                <div className="otp-step-text"><strong>Your account is activated</strong> and you can log in</div>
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

        {/* Form panel — centered vertically since content is short */}
        <main className="auth-form-panel" style={{ alignItems: 'center' }}>
          <div className="form-inner" style={{ paddingTop: 0 }}>

            <div className="form-header">
              <div className="email-badge">
                <span className="email-badge-dot" />
                <span className="email-badge-text">{email}</span>
              </div>
              <p style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 6, marginBottom: 0 }}>
                Wrong email?{' '}
                <Link to="/change-email" style={{ color: 'var(--accent)', fontWeight: 500, textDecoration: 'none' }}>
                  Change it
                </Link>
              </p>
              <h2 className="form-title">Verify your email address</h2>
              <p className="form-subtitle">Enter the 6-digit code we sent to your email to activate your account.</p>
            </div>

            {apiError && <div className="alert alert-error">{apiError}</div>}
            {isExpired && !apiError && (
              <div className="alert alert-error">Your code has expired. Click "Resend code" to get a new one.</div>
            )}

            <form onSubmit={handleSubmit} noValidate>
              <div className="otp-group" onPaste={handlePaste}>
                {digits.map((d, i) => (
                  <input
                    key={i}
                    ref={el => { inputRefs.current[i] = el }}
                    type="text"
                    inputMode="numeric"
                    maxLength={2}
                    value={d}
                    className={`otp-cell${d ? ' filled' : ''}`}
                    onFocus={() => setFocused(i)}
                    onBlur={() => setFocused(-1)}
                    onChange={e => handleChange(i, e)}
                    onKeyDown={e => handleKeyDown(i, e)}
                    autoComplete={i === 0 ? 'one-time-code' : 'off'}
                    aria-label={`Digit ${i + 1}`}
                    disabled={isExpired}
                  />
                ))}
              </div>

              <div className="otp-meta">
                <span style={{ fontSize: 13, color: 'var(--text-3)' }}>
                  {isExpired ? 'Code expired.' : 'Didn\'t get it?'}
                </span>
                <button
                  type="button"
                  className="resend-btn"
                  onClick={handleResend}
                  disabled={cooldown > 0 || resending}
                >
                  {resending ? 'Sending...' : cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend code'}
                </button>
              </div>

              <button type="submit" className="btn-primary" disabled={loading || isExpired} style={{ marginTop: 0 }}>
                {loading
                  ? <span className="spinner" />
                  : <><span>Verify and continue</span><svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7" /></svg></>
                }
              </button>
            </form>

            <div className="otp-hint">
              <svg viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
              <p>Can't find the email? Check your spam folder. The code expires after 15 minutes.</p>
            </div>

            <div className="form-footer">
              <Link to="/register" className="back-link">
                <svg viewBox="0 0 24 24"><path d="M19 12H5M12 19l-7-7 7-7" /></svg>
                Back to registration
              </Link>
            </div>

          </div>
        </main>

      </div>
    </div>
  )
}
