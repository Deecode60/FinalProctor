import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../api/axios'
import '../styles/auth.css'
import PasswordChecklist from '../components/PasswordChecklist'

function extractDomain(email) {
  const match = email.match(/@(.+)$/)
  return match && match[1].includes('.') ? match[1] : null
}

const IconUser    = () => <svg viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
const IconMail    = () => <svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M22 7l-10 7L2 7"/></svg>
const IconLock    = () => <svg viewBox="0 0 24 24"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
const IconEye     = () => <svg viewBox="0 0 24 24"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>
const IconEyeOff  = () => <svg viewBox="0 0 24 24"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
const IconCheck   = () => <svg viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>
const IconInfo    = () => <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
const IconArrow   = () => <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7"/></svg>

export default function Register() {
  const navigate = useNavigate()

  const [form, setForm]             = useState({ name: '', email: '', password: '', confirm: '' })
  const [errors, setErrors]         = useState({})
  const [showPw, setShowPw]         = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [domain, setDomain]         = useState(null)
  const [terms, setTerms]           = useState(false)
  const [loading, setLoading]       = useState(false)
  const [apiError, setApiError]     = useState(null)

  function handleChange(e) {
    const { name, value } = e.target
    setForm(prev => ({ ...prev, [name]: value }))
    setErrors(prev => ({ ...prev, [name]: '' }))
    setApiError(null)
    if (name === 'email') setDomain(extractDomain(value))
  }

  function validate() {
    const errs = {}
    if (!form.name.trim())               errs.name     = 'Please enter your full name.'
    if (!form.email.includes('@'))       errs.email    = 'Please enter a valid email address.'
    if (form.password.length < 8)        errs.password = 'Password must be at least 8 characters.'
    if (form.password !== form.confirm)  errs.confirm  = 'Passwords do not match.'
    if (!terms)                          errs.terms    = 'You must accept the terms to continue.'
    return errs
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const errs = validate()
    if (Object.keys(errs).length) { setErrors(errs); return }

    setLoading(true)
    setApiError(null)

    try {
      await api.post('/accounts/register/', {
        name:             form.name.trim(),
        email:            form.email.trim().toLowerCase(),
        role:             'proctor',
        password:         form.password,
        password_confirm: form.confirm,
      })
      // Store email so the verify page doesn't ask for it again
      sessionStorage.setItem('verify_email', form.email.trim().toLowerCase())
      navigate('/verify-email')
    } catch (err) {
      const data = err.response?.data
      const backendFields = data?.error?.fields

      if (backendFields) {
        const mapped = {}
        if (backendFields.email)            mapped.email    = backendFields.email
        if (backendFields.name)             mapped.name     = backendFields.name
        if (backendFields.password)         mapped.password = backendFields.password
        if (backendFields.password_confirm) mapped.confirm  = backendFields.password_confirm
        if (Object.keys(mapped).length)     setErrors(mapped)
        setApiError(Object.values(backendFields)[0])
      } else {
        setApiError(
          data?.error?.message ||
          data?.detail ||
          'Registration failed. Please check your details and try again.'
        )
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">

      {/* Mobile brand block — slides down when screen shrinks */}
      <div className="mobile-brand-wrap">
        <div className="mobile-brand-inner">
          <div className="mobile-brand-content">
            <div className="mb-top">
              <a href="/" className="wordmark">
                <span className="wordmark-final">Final</span>
                <span className="wordmark-proctor">Proctor</span>
              </a>
              <span style={{ fontSize: 10, fontWeight: 700, color: 'rgba(139,149,176,0.7)', letterSpacing: '.08em', textTransform: 'uppercase' }}>Proctor</span>
            </div>
            <h2 className="mb-headline">
              Join your institution's<br /><em>proctoring team</em>
            </h2>
            <p className="mb-sub">Create your account using your institution email address.</p>
            <div className="step-pills">
              <div className="step-pill active">
                <span className="pill-num">1</span>
                <span className="pill-label" style={{ color: 'var(--brand-text)', fontWeight: 500 }}>Fill details</span>
              </div>
              <div className="step-pill">
                <span className="pill-num">2</span>
                <span className="pill-label">Verify email</span>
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

        {/* Desktop brand panel — collapses when screen shrinks */}
        <aside className="auth-brand">
          <div className="brand-top">
            <a href="/" className="wordmark">
              <span className="wordmark-final">Final</span>
              <span className="wordmark-proctor">Proctor</span>
            </a>
          </div>

          <div className="brand-middle">
            <div className="role-badge">Proctor Registration</div>
            <h1 className="brand-headline">
              Join your institution's<br /><em>proctoring team</em>
            </h1>
            <p className="brand-sub">
              Create your account to start monitoring exams, reviewing flagged events, and keeping your institution's assessments fair.
            </p>
            <ol className="step-list">
              <li className="step-item">
                <div className="step-num">1</div>
                <div className="step-text">
                  <strong>Fill in your details</strong>
                  Your institution is detected automatically from your email domain.
                </div>
              </li>
              <li className="step-item">
                <div className="step-num">2</div>
                <div className="step-text">
                  <strong>Verify your email</strong>
                  A 6-digit code is sent to your inbox. It expires in 15 minutes.
                </div>
              </li>
              <li className="step-item">
                <div className="step-num">3</div>
                <div className="step-text">
                  <strong>Get assigned to exams</strong>
                  Your institution administrator assigns you to scheduled exams.
                </div>
              </li>
            </ol>
          </div>

          <div className="brand-bottom">
            <div className="info-card">
              <div className="info-card-icon"><IconInfo /></div>
              <p className="info-card-text">
                <strong>Are you an institution administrator?</strong>
                Admin accounts are provisioned by the FinalProctor team. Contact{' '}
                <a href="mailto:support@finalproctor.io">support@finalproctor.io</a> to get set up.
              </p>
            </div>
          </div>
        </aside>

        {/* Form panel */}
        <main className="auth-form-panel">
          <div className="form-inner">

            <div className="form-header">
              <h2 className="form-title">Create your account</h2>
              <p className="form-subtitle">Register as a proctor using your institution email address.</p>
            </div>

            {apiError && <div className="alert alert-error">{apiError}</div>}

            <form onSubmit={handleSubmit} noValidate>
              <div className="field-group">

                <div className="field">
                  <label className="field-label" htmlFor="name">Full name</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconUser /></span>
                    <input
                      id="name" name="name" type="text"
                      placeholder="Your full name"
                      autoComplete="name"
                      value={form.name}
                      onChange={handleChange}
                      className={errors.name ? 'input-error' : ''}
                    />
                  </div>
                  {errors.name && <span className="field-error">{errors.name}</span>}
                </div>

                <div className="field">
                  <label className="field-label" htmlFor="email">Institution email address</label>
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
                  {domain && (
                    <span className="domain-tag">
                      <IconCheck />{domain} detected
                    </span>
                  )}
                  {errors.email && <span className="field-error">{errors.email}</span>}
                </div>

                <div className="field">
                  <label className="field-label">Role</label>
                  <div className="role-chip">
                    <span className="role-chip-badge">Proctor</span>
                    <span style={{ fontSize: 13.5 }}>Exam Proctor</span>
                    <span className="role-chip-lock">
                      <svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" fill="none" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                      </svg>
                    </span>
                  </div>
                  <span className="field-hint">Proctor accounts can only be created through this form.</span>
                </div>

                <div className="field">
                  <label className="field-label" htmlFor="password">Password</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconLock /></span>
                    <input
                      id="password" name="password"
                      type={showPw ? 'text' : 'password'}
                      placeholder="Choose a strong password"
                      autoComplete="new-password"
                      value={form.password}
                      onChange={handleChange}
                      className={errors.password ? 'input-error' : ''}
                    />
                    <button type="button" className="pw-toggle" onClick={() => setShowPw(p => !p)} aria-label="Toggle password">
                      {showPw ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                  <PasswordChecklist password={form.password} />
                  {errors.password && <span className="field-error">{errors.password}</span>}
                </div>

                <div className="field">
                  <label className="field-label" htmlFor="confirm">Confirm password</label>
                  <div className="field-input-wrap">
                    <span className="field-icon"><IconLock /></span>
                    <input
                      id="confirm" name="confirm"
                      type={showConfirm ? 'text' : 'password'}
                      placeholder="Repeat your password"
                      autoComplete="new-password"
                      value={form.confirm}
                      onChange={handleChange}
                      className={errors.confirm ? 'input-error' : ''}
                    />
                    <button type="button" className="pw-toggle" onClick={() => setShowConfirm(p => !p)} aria-label="Toggle confirm password">
                      {showConfirm ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                  {errors.confirm && <span className="field-error">{errors.confirm}</span>}
                </div>

              </div>

              <div className="terms-row">
                <input
                  type="checkbox" id="terms" className="terms-checkbox"
                  checked={terms}
                  onChange={e => { setTerms(e.target.checked); setErrors(prev => ({ ...prev, terms: '' })) }}
                />
                <label className="terms-label" htmlFor="terms">
                  I agree to the <a href="#">Terms of Service</a> and <a href="#">Privacy Policy</a>. I understand that exam session data is processed for proctoring purposes only.
                </label>
              </div>
              {errors.terms && (
                <span className="field-error" style={{ display: 'block', marginTop: 6, marginBottom: 4 }}>
                  {errors.terms}
                </span>
              )}

              <button type="submit" className="btn-primary" disabled={loading}>
                {loading ? <span className="spinner" /> : <><span>Create account</span><IconArrow /></>}
              </button>
            </form>

            <div className="form-footer">
              <p>Already have an account? <Link to="/login">Log in</Link></p>
            </div>

            <div className="mobile-admin-note">
              <strong>Are you an institution administrator?</strong>
              Admin accounts are provisioned by the FinalProctor team. Contact{' '}
              <a href="mailto:support@finalproctor.io">support@finalproctor.io</a> to get set up.
            </div>

          </div>
        </main>

      </div>
    </div>
  )
}
