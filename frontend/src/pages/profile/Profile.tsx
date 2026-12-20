import { useState, type FormEvent } from "react"
import { apiClient, baseURL, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import type { Role } from "../../types/User"
import {
  genders, labels, maxLengths, validateBirthDate, validateImage, validatePassword, validateText
} from "../../utils/validation"
import "../auth/Forms.css"

interface Msg { text: string; ok: boolean }

const roleNames: Record<Role, string> = {
  admin: "Administrator",
  author: "Autor",
  fisherman: "Ribolovac"
}

function Notice({ msg }: { msg: Msg | null }) {
  if (!msg) return null
  return <p role={msg.ok ? "status" : "alert"} className={msg.ok ? "form-note" : undefined}>{msg.text}</p>
}

export default function Profile() {
  const { user } = useAuth()
  if (!user) return null

  return <div className="form-card">
    <h1>Moj profil</h1>
    <PhotoSection />
    <DataSection />
    <PasswordSection />
    <RoleSection />
  </div>
}

function PhotoSection() {
  const { user, refreshUser } = useAuth()
  const [file, setFile] = useState<File | null>(null)
  const [msg, setMsg] = useState<Msg | null>(null)
  const [busy, setBusy] = useState(false)
  if (!user) return null

  function choose(selected: File | null) {
    setMsg(null)
    if (selected) {
      const problem = validateImage(selected)
      if (problem) { setMsg({ text: problem, ok: false }); setFile(null); return }
    }
    setFile(selected)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) { setMsg({ text: "Izaberi sliku.", ok: false }); return }
    const body = new FormData()
    body.append("image", file)
    setBusy(true)
    setMsg(null)
    try {
      await apiClient.post("/auth/me/image", body)
      await refreshUser()
      setFile(null)
      event.currentTarget.reset()
      setMsg({ text: "Slika profila je sačuvana.", ok: true })
    } catch (err) { setMsg({ text: errorText(err), ok: false }) }
    finally { setBusy(false) }
  }

  return <article>
    <h2>Slika profila</h2>
    <div className="profile-photo">
      {user.profile_image_url
        ? <img src={new URL(user.profile_image_url, baseURL).href} alt="Slika profila" />
        : <div className="placeholder" aria-hidden="true">{user.first_name.charAt(0).toUpperCase()}</div>}
      <form onSubmit={submit}>
        <input type="file" accept="image/jpeg,image/png,image/webp"
          onChange={event => choose(event.target.files?.[0] ?? null)} />
        <button disabled={busy}>{busy ? "Slanje…" : "Sačuvaj sliku"}</button>
      </form>
    </div>
    <Notice msg={msg} />
  </article>
}

type DataField = keyof typeof maxLengths | "date_of_birth"

function DataSection() {
  const { user, refreshUser } = useAuth()
  const [values, setValues] = useState<Record<DataField, string>>(() => ({
    first_name: user?.first_name ?? "",
    last_name: user?.last_name ?? "",
    email: user?.email ?? "",
    date_of_birth: user?.date_of_birth ?? "",
    gender: user?.gender ?? "",
    country: user?.country ?? "",
    street: user?.street ?? "",
    house_number: user?.house_number ?? ""
  }))
  const [errors, setErrors] = useState<Partial<Record<DataField, string>>>({})
  const [msg, setMsg] = useState<Msg | null>(null)
  const [busy, setBusy] = useState(false)
  if (!user) return null

  function change(field: DataField, value: string) {
    setValues(current => ({ ...current, [field]: value }))
    setErrors(current => ({ ...current, [field]: undefined }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMsg(null)
    const found: Partial<Record<DataField, string>> = {}
    for (const field of Object.keys(maxLengths) as (keyof typeof maxLengths)[]) {
      const message = validateText(field, values[field])
      if (message) found[field] = message
    }
    const birth = validateBirthDate(values.date_of_birth)
    if (birth) found.date_of_birth = birth
    setErrors(found)
    if (Object.keys(found).length) return

    // Šalju se samo polja koja su stvarno promenjena.
    const changes: Record<string, string> = {}
    for (const field of Object.keys(values) as DataField[]) {
      const value = values[field].trim()
      if (value !== (user![field] ?? "")) changes[field] = value
    }
    if (!Object.keys(changes).length) { setMsg({ text: "Nema izmena za čuvanje.", ok: false }); return }

    setBusy(true)
    try {
      await apiClient.patch("/auth/me", changes)
      await refreshUser()
      setMsg({ text: "Profil je uspešno izmenjen.", ok: true })
    } catch (err) { setMsg({ text: errorText(err), ok: false }) }
    finally { setBusy(false) }
  }

  function text(field: DataField, type = "text") {
    return <label>{labels[field]}
      <input type={type} value={values[field]} onChange={event => change(field, event.target.value)} />
      {errors[field] && <small className="field-error">{errors[field]}</small>}
    </label>
  }

  return <article>
    <h2>Podaci o profilu</h2>
    <form onSubmit={submit} noValidate>
      <div className="form-grid">
        {text("first_name")}
        {text("last_name")}
        <div className="wide">{text("email", "email")}</div>
        {text("date_of_birth", "date")}
        <label>{labels.gender}
          <select value={values.gender} onChange={event => change("gender", event.target.value)}>
            {!genders.includes(values.gender) && <option value={values.gender}>{values.gender}</option>}
            {genders.map(item => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        <div className="wide">{text("country")}</div>
        {text("street")}
        {text("house_number")}
      </div>
      <button disabled={busy}>{busy ? "Čuvanje…" : "Sačuvaj izmene"}</button>
    </form>
    <Notice msg={msg} />
  </article>
}

function PasswordSection() {
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  const [repeat, setRepeat] = useState("")
  const [msg, setMsg] = useState<Msg | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMsg(null)
    const problem = !current ? "Unesi trenutnu lozinku."
      : validatePassword(next)
      || (next !== repeat ? "Nova lozinka i potvrda se ne poklapaju." : "")
      || (next === current ? "Nova lozinka mora da se razlikuje od trenutne." : "")
    if (problem) { setMsg({ text: problem, ok: false }); return }

    setBusy(true)
    try {
      await apiClient.patch("/auth/me/password", { current_password: current, new_password: next })
      setCurrent(""); setNext(""); setRepeat("")
      setMsg({ text: "Lozinka je uspešno promenjena.", ok: true })
    } catch (err) { setMsg({ text: errorText(err), ok: false }) }
    finally { setBusy(false) }
  }

  return <article>
    <h2>Promena lozinke</h2>
    <form onSubmit={submit} noValidate>
      <label>Trenutna lozinka
        <input type="password" autoComplete="current-password" value={current}
          onChange={event => setCurrent(event.target.value)} />
      </label>
      <label>Nova lozinka
        <input type="password" autoComplete="new-password" value={next}
          onChange={event => setNext(event.target.value)} />
      </label>
      <label>Ponovi novu lozinku
        <input type="password" autoComplete="new-password" value={repeat}
          onChange={event => setRepeat(event.target.value)} />
      </label>
      <button disabled={busy}>{busy ? "Čuvanje…" : "Promeni lozinku"}</button>
    </form>
    <Notice msg={msg} />
  </article>
}

function RoleSection() {
  const { user } = useAuth()
  const [msg, setMsg] = useState<Msg | null>(null)
  const [busy, setBusy] = useState(false)
  if (!user) return null

  async function request() {
    setBusy(true)
    setMsg(null)
    try {
      const { data } = await apiClient.post("/auth/author-request")
      setMsg({ text: data.message || "Zahtev je poslat administratoru.", ok: true })
    } catch (err) { setMsg({ text: errorText(err), ok: false }) }
    finally { setBusy(false) }
  }

  return <article>
    <h2>Uloga</h2>
    <p>Trenutna uloga: <strong>{roleNames[user.role]}</strong></p>
    {user.role === "fisherman" && <>
      <p>Da bi postavljao ribolovne lokacije, potrebno je da te administrator odobri kao autora.
        Obaveštenje o odluci stiže imejlom.</p>
      <button disabled={busy} onClick={request}>{busy ? "Slanje…" : "Zatraži ulogu autora"}</button>
    </>}
    <Notice msg={msg} />
  </article>
}
