import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import useMe from '../hooks/useMe'
import AdminLayout from '../admin/AdminLayout'
import '../styles/proctor.css'

export default function AdminDashboard() {
  const { me, loading, error, setMe } = useMe()
  const navigate = useNavigate()

  useEffect(() => {
    const saved = localStorage.getItem('theme')
    document.documentElement.dataset.theme = saved ?? 'light'
  }, [])

  useEffect(() => {
    if (!loading && error) {
      sessionStorage.removeItem('tab_auth')
      navigate('/login', { replace: true })
    }
  }, [loading, error, navigate])

  useEffect(() => {
    if (!loading && me && me.role !== 'institution_admin') {
      navigate('/dashboard/proctor', { replace: true })
    }
  }, [loading, me, navigate])

  if (loading || !me || me.role !== 'institution_admin') {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <div style={{ width: 32, height: 32, border: '3px solid rgba(74,114,255,.15)', borderTopColor: '#4A72FF', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg) } }`}</style>
      </div>
    )
  }

  return <AdminLayout me={me} onMeUpdate={setMe} />
}
