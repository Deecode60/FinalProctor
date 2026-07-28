const CHECKS = [
  { key: 'length', label: '8+ characters', test: p => p.length >= 8 },
  { key: 'upper',  label: 'Uppercase',     test: p => /[A-Z]/.test(p) },
  { key: 'lower',  label: 'Lowercase',     test: p => /[a-z]/.test(p) },
  { key: 'symbol', label: 'Symbol',        test: p => /[^A-Za-z0-9]/.test(p) },
]

const Tick = () => (
  <svg width="8" height="8" viewBox="0 0 10 10" fill="none"
    stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"
    style={{ strokeDasharray: 14, strokeDashoffset: 14, animation: 'check-draw 0.2s ease forwards' }}>
    <polyline points="1.5,5.5 4,8 8.5,2" />
  </svg>
)

export default function PasswordChecklist({ password }) {
  if (!password) return null

  return (
    <div className="pw-checklist">
      {CHECKS.map(({ key, label, test }) => {
        const met = test(password)
        return (
          <div key={key} className={`pw-pill${met ? ' met' : ''}`}>
            <div className="pw-pill-dot">{met && <Tick />}</div>
            <span>{label}</span>
          </div>
        )
      })}
    </div>
  )
}

export function passwordMeetsAllRules(password) {
  return CHECKS.every(({ test }) => test(password))
}
