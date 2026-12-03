import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, tokenStore } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))

  useEffect(() => {
    if (!tokenStore.get()) return
    api.get('/api/auth/me').then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    const onLogout = () => setUser(null)
    window.addEventListener('faff:logout', onLogout)
    return () => window.removeEventListener('faff:logout', onLogout)
  }, [])

  const acceptSession = useCallback(({ token, user }) => {
    tokenStore.set(token)
    setUser(user)
  }, [])

  const login = useCallback(async (email, password) => {
    acceptSession(await api.post('/api/auth/login', { email, password }))
  }, [acceptSession])

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  // Role ladder: super_admin > admin > treasurer > accountant > member
  const isFinance = Boolean(user && ['treasurer', 'admin', 'super_admin'].includes(user.role))
  const isAdmin = Boolean(user && ['admin', 'super_admin'].includes(user.role))
  const isSuperAdmin = user?.role === 'super_admin'
  const canReceive = Boolean(user && ['accountant', 'treasurer', 'admin', 'super_admin'].includes(user.role))
  const canRecord = Boolean(user && ['accountant', 'admin', 'super_admin'].includes(user.role))

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, acceptSession, isFinance, isAdmin, isSuperAdmin, canReceive, canRecord }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
