import { useState, useEffect, useRef } from 'react'
import api from '../api/axios'

const POLL_MS = 30_000

export default function useFlagCount() {
  const [count, setCount] = useState(null)
  const timer = useRef(null)

  const fetch = () => {
    api.get('/sessions/flags/open-count/')
      .then(res => setCount(res.data.open_flags ?? 0))
      .catch(() => {})
  }

  useEffect(() => {
    fetch()
    timer.current = setInterval(fetch, POLL_MS)
    return () => clearInterval(timer.current)
  }, [])

  return count
}
