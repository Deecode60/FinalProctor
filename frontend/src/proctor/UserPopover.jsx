import { useState, useRef, useEffect } from 'react'
import api from '../api/axios'

const IcUser   = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
const IcLock   = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
const IcLogout = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
const IcCam    = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>
const IcCheck  = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{ width: 12, height: 12, marginRight: 4 }}><polyline points="20 6 9 17 4 12"/></svg>
const IcEye    = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ width: 15, height: 15 }}><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>
const IcEyeOff = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ width: 15, height: 15 }}><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>

function initials(name = '') {
  return name.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase()
}

/**
 * Controlled popover + profile sheets.
 * ProctorLayout owns the open/close state and anchor position.
 */
export default function UserPopover({ open, onClose, style, me, onMeUpdate, onLogout }) {
  const [sheet,    setSheet]    = useState(null)
  const [lightbox, setLightbox] = useState(false)

  function openSheet(type) { onClose(); setSheet(type) }

  return (
    <>
      {lightbox && me?.avatar_url && (
        <div className="av-lightbox" onClick={() => setLightbox(false)}>
          <img src={me.avatar_url} alt={me?.name ?? ''} />
        </div>
      )}

      <div
        className={`usr-pop${open ? ' show' : ''}`}
        style={style}
        onClick={e => e.stopPropagation()}
      >
        <div className="up-head">
          <div
            className="up-av"
            onClick={() => me?.avatar_url && setLightbox(true)}
            style={{ cursor: me?.avatar_url ? 'zoom-in' : 'default' }}
          >
            {me?.avatar_url ? <img src={me.avatar_url} alt="" /> : initials(me?.name ?? '')}
          </div>
          <div className="up-info">
            <div className="up-nm">{me?.name}</div>
            <div className="up-em">{me?.email}</div>
            <div className="up-rl">{me?.role === 'institution_admin' ? 'Admin' : 'Proctor'}</div>
          </div>
        </div>
        <div className="up-sep" />
        <button className="up-item" onClick={() => openSheet('edit')}>
          <IcUser /> Edit Profile
        </button>
        <button className="up-item" onClick={() => openSheet('password')}>
          <IcLock /> Change Password
        </button>
        <div className="up-sep" />
        <button className="up-item danger" onClick={onLogout}>
          <IcLogout /> Log out
        </button>
      </div>

      <EditProfileSheet
        open={sheet === 'edit'}
        onClose={() => setSheet(null)}
        me={me}
        onSaved={onMeUpdate}
      />
      <ChangePasswordSheet
        open={sheet === 'password'}
        onClose={() => setSheet(null)}
      />
    </>
  )
}

/* ── Edit Profile sheet ──────────────────────────────────────────────────── */
function EditProfileSheet({ open, onClose, me, onSaved }) {
  const [name, setName]       = useState('')
  const [preview, setPreview] = useState(null)
  const [file, setFile]       = useState(null)
  const [saving, setSaving]   = useState(false)
  const [ok, setOk]           = useState(false)
  const [err, setErr]         = useState('')
  const [lightbox, setLightbox] = useState(false)
  const inputRef = useRef(null)

  /* Email change sub-flow state */
  const [emailStep,    setEmailStep]    = useState(null)  // null | 'request' | 'confirm'
  const [newEmail,     setNewEmail]     = useState('')
  const [emailPw,      setEmailPw]      = useState('')
  const [otp,          setOtp]          = useState('')
  const [emailErr,     setEmailErr]     = useState('')
  const [emailSaving,  setEmailSaving]  = useState(false)
  const [pendingEmail, setPendingEmail] = useState('')

  useEffect(() => {
    if (open) {
      setName(me?.name ?? '')
      setPreview(me?.avatar_url ?? null)
      setFile(null); setOk(false); setErr('')
      setEmailStep(null); setNewEmail(''); setEmailPw(''); setOtp('')
      setEmailErr(''); setPendingEmail('')
    }
  }, [open, me])

  function pickFile(e) {
    const f = e.target.files?.[0]
    if (!f) return
    setFile(f)
    const reader = new FileReader()
    reader.onload = ev => setPreview(ev.target.result)
    reader.readAsDataURL(f)
  }

  async function save() {
    if (!name.trim()) { setErr('Name cannot be empty.'); return }
    setSaving(true); setErr(''); setOk(false)
    try {
      const form = new FormData()
      form.append('name', name.trim())
      if (file) form.append('avatar', file)
      // Delete Content-Type so the browser sets it with the correct multipart boundary.
      // Without this, the axios instance default 'application/json' would be sent instead.
      const res = await api.patch('/accounts/me/', form, {
        transformRequest: [(data, headers) => {
          if (headers) { delete headers['Content-Type']; delete headers['content-type'] }
          return data
        }],
      })
      onSaved?.(res.data)
      setOk(true)
      setTimeout(onClose, 1200)
    } catch (e) {
      const data = e.response?.data ?? {}
      const msg = data.detail
        ?? data.name?.[0]
        ?? data.avatar?.[0]
        ?? data.non_field_errors?.[0]
        ?? Object.values(data).flat().find(v => typeof v === 'string')
        ?? `Save failed (${e.response?.status ?? 'network error'}). Please try again.`
      setErr(typeof msg === 'string' ? msg : 'Something went wrong.')
    } finally {
      setSaving(false)
    }
  }

  async function requestEmailChange() {
    if (!newEmail.trim()) { setEmailErr('Enter your new email address.'); return }
    if (!emailPw)         { setEmailErr('Enter your current password to confirm.'); return }
    setEmailSaving(true); setEmailErr('')
    try {
      await api.post('/accounts/me/request-email-change/', {
        new_email: newEmail.trim().toLowerCase(),
        password:  emailPw,
      })
      setPendingEmail(newEmail.trim().toLowerCase())
      setEmailStep('confirm')
      setOtp('')
    } catch (e) {
      const err = e.response?.data?.error ?? {}
      setEmailErr(err.fields?.new_email ?? err.fields?.password ?? err.message ?? 'Something went wrong.')
    } finally {
      setEmailSaving(false)
    }
  }

  async function confirmEmailChange() {
    if (otp.length !== 6) { setEmailErr('Enter the 6-digit code from your email.'); return }
    setEmailSaving(true); setEmailErr('')
    try {
      await api.post('/accounts/me/confirm-email-change/', { otp })
      onSaved?.({ ...me, email: pendingEmail })
      setEmailStep('done')
    } catch (e) {
      const err = e.response?.data?.error ?? {}
      setEmailErr(err.fields?.otp ?? err.message ?? 'Invalid or expired code.')
    } finally {
      setEmailSaving(false)
    }
  }

  return (
    <div className={`sheet-wrap${open ? ' open' : ''}`} onClick={onClose}>
      <div className="sheet-backdrop" />
      <div className="sheet" onClick={e => e.stopPropagation()}>
        <div className="sheet-hd">
          <span className="sheet-title">Edit Profile</span>
          <button className="sheet-x" onClick={onClose}>&#x2715;</button>
        </div>
        <div className="sheet-body">
          {lightbox && preview && (
            <div className="av-lightbox" onClick={() => setLightbox(false)}>
              <img src={preview} alt="" />
            </div>
          )}
          <div className="av-upload">
            <div
              className="av-circle"
              onClick={() => preview && setLightbox(true)}
              style={{ cursor: preview ? 'zoom-in' : 'default', width: 72, height: 72, fontSize: 22, fontWeight: 700 }}
            >
              {preview ? <img src={preview} alt="" /> : initials(me?.name ?? '')}
            </div>
            <button type="button" className="btn-edit-pic" onClick={() => inputRef.current?.click()}>
              <IcCam /> Edit picture
            </button>
            <input ref={inputRef} type="file" accept="image/*" style={{ display: 'none' }} onChange={pickFile} />
          </div>

          <div className="field-grp">
            <label>Full name</label>
            <input className="field-inp" value={name} onChange={e => setName(e.target.value)} placeholder="Your full name" />
          </div>

          {/* Email section */}
          <div className="field-grp">
            <label>Email address</label>
            <input className="field-inp" value={me?.email ?? ''} readOnly style={{ opacity: .6, cursor: 'default' }} />

            {emailStep === null && (
              <button
                type="button"
                onClick={() => { setEmailStep('request'); setEmailErr('') }}
                style={{ marginTop: 6, fontSize: 12.5, color: 'var(--accent)', background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontFamily: 'inherit', fontWeight: 600 }}
              >
                Change email address
              </button>
            )}

            {emailStep === 'request' && (
              <div style={{ marginTop: 10, padding: '14px', background: 'var(--bg)', borderRadius: 10, border: '1px solid var(--border)' }}>
                <div className="field-grp" style={{ marginBottom: 10 }}>
                  <label style={{ fontSize: 12 }}>New email address</label>
                  <input
                    className="field-inp"
                    type="email"
                    value={newEmail}
                    onChange={e => { setNewEmail(e.target.value); setEmailErr('') }}
                    placeholder="new@youruniversity.edu"
                    autoFocus
                  />
                </div>
                <div className="field-grp" style={{ marginBottom: 10 }}>
                  <label style={{ fontSize: 12 }}>Current password</label>
                  <input
                    className="field-inp"
                    type="password"
                    value={emailPw}
                    onChange={e => { setEmailPw(e.target.value); setEmailErr('') }}
                    placeholder="Confirm with your password"
                  />
                </div>
                {emailErr && <span className="sheet-err" style={{ marginBottom: 8, display: 'block' }}>{emailErr}</span>}
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    type="button"
                    className="btn-cancel"
                    style={{ flex: 'none', padding: '8px 14px', fontSize: 12.5 }}
                    onClick={() => { setEmailStep(null); setEmailErr('') }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="btn-save"
                    style={{ flex: 1, padding: '8px 14px', fontSize: 12.5 }}
                    disabled={emailSaving}
                    onClick={requestEmailChange}
                  >
                    {emailSaving ? <span className="spin" /> : 'Send Code'}
                  </button>
                </div>
              </div>
            )}

            {emailStep === 'confirm' && (
              <div style={{ marginTop: 10, padding: '14px', background: 'var(--bg)', borderRadius: 10, border: '1px solid var(--border)' }}>
                <p style={{ fontSize: 12.5, color: 'var(--text-2)', marginBottom: 10 }}>
                  A 6-digit code was sent to <strong style={{ color: 'var(--text)' }}>{pendingEmail}</strong>. Enter it below to confirm.
                </p>
                <div className="field-grp" style={{ marginBottom: 10 }}>
                  <label style={{ fontSize: 12 }}>Verification code</label>
                  <input
                    className="field-inp"
                    value={otp}
                    onChange={e => { setOtp(e.target.value.replace(/\D/g, '').slice(0, 6)); setEmailErr('') }}
                    placeholder="6-digit code"
                    inputMode="numeric"
                    autoFocus
                    style={{ letterSpacing: '0.2em', fontSize: 18, textAlign: 'center' }}
                  />
                </div>
                {emailErr && <span className="sheet-err" style={{ marginBottom: 8, display: 'block' }}>{emailErr}</span>}
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    type="button"
                    className="btn-cancel"
                    style={{ flex: 'none', padding: '8px 14px', fontSize: 12.5 }}
                    onClick={() => { setEmailStep('request'); setEmailErr('') }}
                  >
                    Back
                  </button>
                  <button
                    type="button"
                    className="btn-save"
                    style={{ flex: 1, padding: '8px 14px', fontSize: 12.5 }}
                    disabled={emailSaving || otp.length !== 6}
                    onClick={confirmEmailChange}
                  >
                    {emailSaving ? <span className="spin" /> : 'Verify'}
                  </button>
                </div>
              </div>
            )}

            {emailStep === 'done' && (
              <span className="sheet-ok" style={{ marginTop: 6 }}>
                <IcCheck />Email updated to {pendingEmail}
              </span>
            )}
          </div>

          {err && <span className="sheet-err">{err}</span>}
          {ok  && <span className="sheet-ok"><IcCheck />Saved</span>}
        </div>
        <div className="sheet-foot">
          {(emailStep === 'request' || emailStep === 'confirm') ? (
            <p style={{ fontSize: 12.5, color: 'var(--text-3)', textAlign: 'center', margin: 0 }}>
              Complete the email change above before saving.
            </p>
          ) : (
            <button className="btn-save" disabled={saving} onClick={save}>
              {saving ? <span className="spin" /> : 'Save Changes'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

/* ── Change Password sheet ───────────────────────────────────────────────── */
function ChangePasswordSheet({ open, onClose }) {
  const [form, setForm]     = useState({ old: '', next: '', confirm: '' })
  const [show, setShow]     = useState({ old: false, next: false, confirm: false })
  const [saving, setSaving] = useState(false)
  const [ok, setOk]         = useState(false)
  const [errs, setErrs]     = useState({})

  useEffect(() => {
    if (open) { setForm({ old: '', next: '', confirm: '' }); setErrs({}); setOk(false) }
  }, [open])

  function toggle(k) { setShow(p => ({ ...p, [k]: !p[k] })) }
  function set(k, v) { setForm(p => ({ ...p, [k]: v })); setErrs(p => ({ ...p, [k]: '' })) }

  async function save() {
    const e = {}
    if (!form.old)                  e.old     = 'Enter your current password.'
    if (form.next.length < 8)       e.next    = 'Password must be at least 8 characters.'
    if (form.next !== form.confirm)  e.confirm = 'Passwords do not match.'
    if (Object.keys(e).length)      { setErrs(e); return }

    setSaving(true); setOk(false)
    try {
      await api.post('/accounts/me/change-password/', {
        old_password: form.old,
        new_password: form.next,
      })
      setOk(true)
      setTimeout(onClose, 1400)
    } catch (ex) {
      const err = ex.response?.data?.error ?? {}
      setErrs({
        old:  err.fields?.old_password ?? '',
        next: err.fields?.new_password ?? '',
        _:    err.message ?? 'Something went wrong.',
      })
    } finally {
      setSaving(false)
    }
  }

  function PwField({ label, k }) {
    return (
      <div className="field-grp">
        <label>{label}</label>
        <div style={{ position: 'relative' }}>
          <input
            className="field-inp"
            type={show[k] ? 'text' : 'password'}
            value={form[k]}
            onChange={e => set(k, e.target.value)}
            style={{ paddingRight: 40 }}
          />
          <button
            type="button"
            onClick={() => toggle(k)}
            style={{ position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-3)', display: 'flex' }}
          >
            {show[k] ? <IcEyeOff /> : <IcEye />}
          </button>
        </div>
        {errs[k] && <span className="sheet-err">{errs[k]}</span>}
      </div>
    )
  }

  return (
    <div className={`sheet-wrap${open ? ' open' : ''}`} onClick={onClose}>
      <div className="sheet-backdrop" />
      <div className="sheet" onClick={e => e.stopPropagation()}>
        <div className="sheet-hd">
          <span className="sheet-title">Change Password</span>
          <button className="sheet-x" onClick={onClose}>&#x2715;</button>
        </div>
        <div className="sheet-body">
          <PwField label="Current password" k="old" />
          <PwField label="New password" k="next" />
          <PwField label="Confirm new password" k="confirm" />
          {errs._ && <span className="sheet-err">{errs._}</span>}
          {ok      && <span className="sheet-ok">Password updated successfully.</span>}
        </div>
        <div className="sheet-foot">
          <button className="btn-save" disabled={saving} onClick={save}>
            {saving ? <span className="spin" /> : 'Update Password'}
          </button>
        </div>
      </div>
    </div>
  )
}
