import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api', timeout: 12000 })
let accessToken = null
export function setAccessToken(token) {
  accessToken = token
  if (token) api.defaults.headers.common.Authorization = `Bearer ${token}`
  else delete api.defaults.headers.common.Authorization
}
export function messageFromError(error) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) return detail.map((item) => item.msg).filter(Boolean).join('; ')
  if (detail) return detail
  if (error?.code === 'ECONNABORTED' || error?.code === 'ERR_NETWORK') return 'Could not reach the API. Check that the backend is running.'
  return error?.message || 'Something went wrong. Please try again.'
}
api.interceptors.response.use((response) => response, (error) => {
  if (error.response?.status === 401 && accessToken) {
    setAccessToken(null)
    window.dispatchEvent(new Event('meditriage:session-expired'))
  }
  return Promise.reject(error)
})
