import { Link, NavLink } from "react-router-dom"
import { useAuth } from "../context/AuthContext"

export default function Navbar() {
  const { user, logout } = useAuth()

  return <>
    <header><nav>
      <Link className="brand" to="/">≋ Na vodi</Link>
      {user && <>
        <NavLink to="/locations">Lokacije</NavLink>
        {user.role === "admin" && <NavLink to="/admin">Zahtevi</NavLink>}
        <span>{user.first_name}</span>
        <button onClick={logout}>Odjava</button>
      </>}
    </nav></header>
  </>
}
