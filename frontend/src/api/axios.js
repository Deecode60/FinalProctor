import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/api` : '/api',
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
})

let refreshing = false
let queue = []

function drainQueue(error) {
  queue.forEach(({ resolve, reject }) => error ? reject(error) : resolve())
  queue = []
}

api.interceptors.response.use(
  res => res,
  async err => {
    const original = err.config

    // Not a 401 or already retried — pass through
    if (err.response?.status !== 401 || original._retry) {
      return Promise.reject(err)
    }

    // Auth endpoints that return 401 as expected behavior (wrong password, expired token):
    // pass the error straight to the caller — do NOT redirect or reload.
    if (original.url?.includes('/accounts/login') || original.url?.includes('/accounts/register')) {
      return Promise.reject(err)
    }

    // Refresh call itself failing — session is dead, force logout
    if (original.url?.includes('token/refresh')) {
      ;['tab_auth', 'admin_page', 'proctor_page', 'eh_session', 'eh_semester'].forEach(k => sessionStorage.removeItem(k))
      window.location.href = '/login'
      return Promise.reject(err)
    }

    if (refreshing) {
      // Queue this request until the in-flight refresh settles
      return new Promise((resolve, reject) => {
        queue.push({ resolve, reject })
      }).then(() => api(original)).catch(() => Promise.reject(err))
    }

    original._retry = true
    refreshing = true

    try {
      await api.post('/accounts/token/refresh/', {}, { withCredentials: true })
      drainQueue(null)
      return api(original)
    } catch (refreshErr) {
      drainQueue(refreshErr)
      ;['tab_auth', 'admin_page', 'proctor_page', 'eh_session', 'eh_semester'].forEach(k => sessionStorage.removeItem(k))
      window.location.href = '/login'
      return Promise.reject(refreshErr)
    } finally {
      refreshing = false
    }
  }
)

export default api
