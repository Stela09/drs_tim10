import { Routes, Route, Navigate } from "react-router-dom"
import { useAuth } from "../context/AuthContext"
import Login from "../pages/auth/Login"

export default function AppRoutes() {
  const { user, logout } = useAuth()
  return <Routes>
    <Route path="/login" element={user ? <Navigate to="/locations" replace /> : <Login />} />
    <Route path="/locations" element={user
      ? <><h1>Ribolovne lokacije</h1><button onClick={logout}>Odjava</button></>
      : <Navigate to="/login" replace />} />
    <Route path="*" element={<Navigate to="/locations" replace />} />
  </Routes>
}
