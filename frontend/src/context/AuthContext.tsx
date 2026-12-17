import { createContext, useContext, useEffect, useState, type ReactNode } from "react"
import { apiClient, errorText, tokenKey } from "../api/apiClient"
import type { User } from "../types/User"

interface Auth {
  user: User | null
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<Auth | null>(null)

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error("Nedostaje AuthProvider")
  return auth
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState("")

  function clearSession() {
    sessionStorage.removeItem(tokenKey)
    setUser(null)
  }

  async function refreshUser() {
    const token = sessionStorage.getItem(tokenKey)
    const response = await apiClient.get<User>("/auth/me")
    if (token === sessionStorage.getItem(tokenKey)) setUser(response.data)
  }

  useEffect(() => {
    window.addEventListener("session-expired", clearSession)
    if (sessionStorage.getItem(tokenKey)) {
      refreshUser().catch(error => {
        clearSession()
        setMessage(errorText(error))
      }).finally(() => setLoading(false))
    } else setLoading(false)
    return () => window.removeEventListener("session-expired", clearSession)
  }, [])

  async function login(email: string, password: string) {
    setMessage("")
    const { data } = await apiClient.post("/auth/login", { email, password })
    sessionStorage.setItem(tokenKey, data.access_token)
    try { await refreshUser() }
    catch (error) { clearSession(); throw error }
  }

  async function logout() {
    try { await apiClient.post("/auth/logout") }
    catch { setMessage("Lokalno si odjavljen. Server nije potvrdio opoziv tokena.") }
    finally { clearSession() }
  }

  if (loading) return <main>Učitavanje profila…</main>
  return <AuthContext.Provider value={{ user, login, logout, refreshUser }}>
    {message && <p role="alert">{message}</p>}
    {children}
  </AuthContext.Provider>
}
