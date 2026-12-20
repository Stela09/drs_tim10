import { useState, type FormEvent } from "react"
import { Link, useLocation } from "react-router-dom"
import { useAuth } from "../../context/AuthContext"
import { errorText } from "../../api/apiClient"
import "./Forms.css"

export default function Login() {
  const { login } = useAuth()
  const location = useLocation()
  const registered = Boolean((location.state as { registered?: boolean } | null)?.registered)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError("")
    try { await login(String(form.get("email")).trim(), String(form.get("password"))) }
    catch (err) { setError(errorText(err)) }
    finally { setBusy(false) }
  }

  return <form className="login" onSubmit={submit}>
    <h1>Prijava</h1>
    {registered && <p role="status" className="form-note">Registracija je uspešna. Prijavi se.</p>}
    <label>Imejl<input type="email" name="email" autoComplete="username" required /></label>
    <label>Lozinka<input type="password" name="password" autoComplete="current-password" required /></label>
    {error && <p role="alert">{error}</p>}
    <button disabled={busy}>{busy ? "Prijavljivanje…" : "Prijavi se"}</button>
    <p>Nemaš nalog? <Link to="/register">Registruj se</Link></p>
  </form>
}
