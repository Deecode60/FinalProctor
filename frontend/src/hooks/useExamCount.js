import { useState, useEffect, useRef } from 'react'
import api from '../api/axios'

const POLL_MS = 5 * 60_000  // 5 minutes — exam assignments change rarely

export default function useExamCount() {
  const [count, setCount] = useState(null)
  const timer = useRef(null)

  const load = () => {
    api.get('/sessions/dashboard/')
      .then(res => setCount(res.data.upcoming_exams ?? 0))
      .catch(() => {})
  }

  useEffect(() => {
    load()
    timer.current = setInterval(load, POLL_MS)
    return () => clearInterval(timer.current)
  }, [])

  return count
}
