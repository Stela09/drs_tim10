import { useEffect, useState } from "react"
import { apiClient, errorText } from "../../api/apiClient"
import type { Role, User } from "../../types/User"
import "./Users.css"

const roles: Record<Role, string> = {
  admin: "Administrator",
  author: "Autor",
  fisherman: "Ribolovac"
}

export default function Users() {
  const [users, setUsers] = useState<User[]>([])
  const [search, setSearch] = useState("")
  const [role, setRole] = useState("")
  const [loading, setLoading] = useState(true)
  const [deleting, setDeleting] = useState<number | null>(null)
  const [error, setError] = useState("")
  const [message, setMessage] = useState("")
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setMessage("")
    apiClient.get<User[]>("/admin/users", { signal: controller.signal })
      .then(response => setUsers(response.data))
      .catch(err => {
        if (!controller.signal.aborted) setError(errorText(err))
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [reload])

  const query = search.trim().toLowerCase()
  const results = users.filter(user => {
    const text = [user.first_name, user.last_name, user.email].join(" ").toLowerCase()
    return (!role || user.role === role) && text.includes(query)
  })

  async function deleteUser(user: User) {
    if (user.role === "admin" || deleting !== null) return
    if (!window.confirm("Trajno obrisati nalog " + user.email + "?")) return

    setDeleting(user.id)
    setError("")
    setMessage("")
    try {
      await apiClient.delete("/admin/users/" + user.id)
      setUsers(current => current.filter(item => item.id !== user.id))
      setMessage("Obrisan je nalog " + user.email + ".")
    } catch (err) {
      setError(errorText(err))
    } finally {
      setDeleting(null)
    }
  }

  return <div className="users">
    <h1>Korisnici</h1>
    <div className="user-filters">
      <label>Pretraga
        <input type="search" placeholder="Ime, prezime ili imejl" value={search}
          onChange={event => setSearch(event.target.value)} />
      </label>
      <label>Uloga
        <select value={role} onChange={event => setRole(event.target.value)}>
          <option value="">Sve uloge</option>
          {Object.entries(roles).map(([key, name]) =>
            <option key={key} value={key}>{name}</option>)}
        </select>
      </label>
      <button disabled={loading || deleting !== null}
        onClick={() => setReload(value => value + 1)}>Osveži</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    {loading ? <p>Učitavanje korisnika…</p> : <>
      {!results.length && !error && <p>{users.length ? "Nema rezultata za izabrane filtere." : "Nema korisnika."}</p>}
      {results.map(user => <article key={user.id}>
        <div>
          <strong>{user.first_name} {user.last_name}</strong>
          <div>{user.email}</div>
        </div>
        <small>{roles[user.role]}</small>
        {user.role !== "admin" && <button className="danger"
          disabled={deleting !== null} onClick={() => deleteUser(user)}>
          {deleting === user.id ? "Brisanje…" : "Obriši nalog"}
        </button>}
      </article>)}
    </>}
  </div>
}
