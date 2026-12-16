import { createContext, useContext, useEffect, useState } from 'react'
import { api, setAccessToken } from '../services/api'

const AuthContext = createContext(null)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [token, setToken] = useState(null)
  useEffect(() => {
    const endSession = () => { setAccessToken(null); setToken(null); setUser(null) }
    window.addEventListener('meditriage:session-expired', endSession)
    return () => window.removeEventListener('meditriage:session-expired', endSession)
  }, [])
  async function login(email, password) {
    const { data } = await api.post('/auth/login', { email, password })
    setAccessToken(data.access_token)
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }
  function logout() { setAccessToken(null); setToken(null); setUser(null) }
  return <AuthContext.Provider value={{ user, token, login, logout }}>{children}</AuthContext.Provider>
}
export function useAuth() { return useContext(AuthContext) }
