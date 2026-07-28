import { useState, useEffect } from 'react'
import api from '../api/axios'

export default function useMe() {
  const [me, setMe]         = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError]   = useState(null)

  useEffect(() => {
    // Tab isolation: require a sessionStorage marker set at login time.
    // sessionStorage is cleared when the tab is closed or a new tab is opened,
    // so copy-pasting the URL into a fresh tab will redirect to login.
    if (!sessionStorage.getItem('tab_auth')) {
      setError(new Error('no_tab_auth'))
      setLoading(false)
      return
    }

    let cancelled = false
    api.get('/accounts/me/')
      .then(res => { if (!cancelled) setMe(res.data) })
      .catch(err => { if (!cancelled) setError(err) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  const refresh = () => {
    api.get('/accounts/me/').then(res => setMe(res.data)).catch(() => {})
  }

  return { me, loading, error, refresh, setMe }
}
