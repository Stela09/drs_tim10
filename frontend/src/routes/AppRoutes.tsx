import { Routes, Route, Navigate } from "react-router-dom"
import { useAuth } from "../context/AuthContext"
import ProtectedRoute from "./ProtectedRoute"
import Login from "../pages/auth/Login"
import Register from "../pages/auth/Register"
import Profile from "../pages/profile/Profile"
import Locations from "../pages/locations/Locations"
import Requests from "../pages/admin/Requests"
import Users from "../pages/admin/Users"

export default function AppRoutes() {
  const { user } = useAuth()
  const home = user?.role === "admin" ? "/admin" : "/locations"
  return <Routes>
    <Route path="/login" element={user ? <Navigate to={home} replace /> : <Login />} />
    <Route path="/register" element={user ? <Navigate to={home} replace /> : <Register />} />
    <Route element={<ProtectedRoute />}>
      <Route path="/locations" element={<Locations />} />
      <Route path="/profile" element={<Profile />} />
    </Route>
    <Route element={<ProtectedRoute roles={["admin"]} />}>
      <Route path="/admin" element={<Requests />} />
      <Route path="/admin/users" element={<Users />} />
    </Route>
    <Route path="*" element={<Navigate to={user ? home : "/login"} replace />} />
  </Routes>
}
