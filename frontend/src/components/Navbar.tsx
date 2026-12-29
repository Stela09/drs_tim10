import { useEffect, useState } from "react"
import { Link, NavLink } from "react-router-dom"
import { useAuth } from "../context/AuthContext"
import { connectSocket } from "../services/socketService"

export default function Navbar() {
  const { user, logout } = useAuth()
  const [notice, setNotice] = useState("")
  useEffect(() => {
    setNotice("")
    if (!user) return
    const socket = connectSocket("/notifications")
    socket.on("new_catch", data => setNotice("Novi ulov · " + data.location_name))
    return () => { socket.disconnect() }
  }, [user])

  return <>
    <header><nav>
      <Link className="brand" to="/">≋ Na vodi</Link>
      {user && <>
        <NavLink to="/locations" end>Lokacije</NavLink>
        <NavLink to="/popular">Popularno</NavLink>
        <NavLink to="/my-locations">Moje</NavLink>
        <NavLink to="/catches">Ulovi</NavLink>
        {user.role === "admin" && <>
          <NavLink to="/admin" end>Zahtevi</NavLink>
          <NavLink to="/admin/users">Korisnici</NavLink>
          <NavLink to="/admin/reports">Izveštaji</NavLink>
        </>}
        <NavLink to="/profile">Profil · {user.first_name}</NavLink>
        <button onClick={logout}>Odjava</button>
      </>}
      {!user && <>
        <NavLink to="/login">Prijava</NavLink>
        <NavLink to="/register">Registracija</NavLink>
      </>}
    </nav></header>
    {notice && <aside role="status">{notice} <button onClick={() => setNotice("")}>Zatvori</button></aside>}
  </>
}
