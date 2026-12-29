import { Routes, Route, Navigate } from "react-router-dom"
import { useAuth } from "../context/AuthContext"
import ProtectedRoute from "./ProtectedRoute"
import Login from "../pages/auth/Login"
import Register from "../pages/auth/Register"
import Profile from "../pages/profile/Profile"
import Locations from "../pages/locations/Locations"
import LocationDetail from "../pages/locations/LocationDetail"
import LocationForm from "../pages/locations/LocationForm"
import Popular from "../pages/locations/Popular"
import MyLocations from "../pages/locations/MyLocations"
import AuthorProfile from "../pages/authors/AuthorProfile"
import MyCatches from "../pages/catches/MyCatches"
import Requests from "../pages/admin/Requests"
import Users from "../pages/admin/Users"
import Reports from "../pages/admin/Reports"

export default function AppRoutes() {
  const { user } = useAuth()
  const home = user?.role === "admin" ? "/admin" : "/locations"
  return <Routes>
    <Route path="/login" element={user ? <Navigate to={home} replace /> : <Login />} />
    <Route path="/register" element={user ? <Navigate to={home} replace /> : <Register />} />
    <Route element={<ProtectedRoute />}>
      <Route path="/locations" element={<Locations />} />
      <Route path="/locations/:id" element={<LocationDetail />} />
      <Route path="/popular" element={<Popular />} />
      <Route path="/my-locations" element={<MyLocations />} />
      <Route path="/catches" element={<MyCatches />} />
      <Route path="/authors/:id" element={<AuthorProfile />} />
      <Route path="/profile" element={<Profile />} />
    </Route>
    <Route element={<ProtectedRoute roles={["author"]} />}>
      <Route path="/locations/new" element={<LocationForm />} />
      <Route path="/locations/:id/edit" element={<LocationForm />} />
    </Route>
    <Route element={<ProtectedRoute roles={["admin"]} />}>
      <Route path="/admin" element={<Requests />} />
      <Route path="/admin/users" element={<Users />} />
      <Route path="/admin/reports" element={<Reports />} />
    </Route>
    <Route path="*" element={<Navigate to={user ? home : "/login"} replace />} />
  </Routes>
}
