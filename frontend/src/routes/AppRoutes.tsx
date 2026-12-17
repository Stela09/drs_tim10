import { Routes, Route, Navigate } from "react-router-dom"

export default function AppRoutes() {
  return <Routes>
    <Route path="/locations" element={<h1>Ribolovne lokacije</h1>} />
    <Route path="*" element={<Navigate to="/locations" replace />} />
  </Routes>
}
