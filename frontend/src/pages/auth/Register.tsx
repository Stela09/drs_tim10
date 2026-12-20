import { useState, type FormEvent } from "react"
import { Link, Navigate, useNavigate } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import {
  genders, labels, maxLengths, validateBirthDate, validatePassword, validateText
} from "../../utils/validation"
import "./Forms.css"

type Field = keyof typeof maxLengths | "password" | "date_of_birth"
type Values = Record<Field, string>

const empty: Values = {
  first_name: "", last_name: "", email: "", password: "", date_of_birth: "",
  gender: "", country: "", street: "", house_number: ""
}

function validate(values: Values): Partial<Record<Field, string>> {
  const errors: Partial<Record<Field, string>> = {}
  for (const field of Object.keys(maxLengths) as (keyof typeof maxLengths)[]) {
    const message = validateText(field, values[field])
    if (message) errors[field] = message
  }
  const password = validatePassword(values.password)
  if (password) errors.password = password
  const birth = validateBirthDate(values.date_of_birth)
  if (birth) errors.date_of_birth = birth
  return errors
}

export default function Register() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState<Values>(empty)
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({})
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  function change(field: Field, value: string) {
    setValues(current => ({ ...current, [field]: value }))
    setErrors(current => ({ ...current, [field]: undefined }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length) return

    const body: Record<string, string> = { password: values.password, date_of_birth: values.date_of_birth }
    for (const field of Object.keys(maxLengths) as (keyof typeof maxLengths)[]) {
      body[field] = values[field].trim()
    }

    setBusy(true)
    try {
      await apiClient.post("/auth/register", body)
      navigate("/login", { replace: true, state: { registered: true } })
    } catch (err) { setError(errorText(err)) }
    finally { setBusy(false) }
  }

  function text(field: Field, type = "text", autoComplete?: string) {
    return <label>{labels[field]}
      <input type={type} value={values[field]} autoComplete={autoComplete}
        onChange={event => change(field, event.target.value)} />
      {errors[field] && <small className="field-error">{errors[field]}</small>}
    </label>
  }

  return <form className="login form-card" onSubmit={submit} noValidate>
    <h1>Registracija</h1>
    <div className="form-grid">
      {text("first_name", "text", "given-name")}
      {text("last_name", "text", "family-name")}
      <div className="wide">{text("email", "email", "username")}</div>
      <div className="wide">{text("password", "password", "new-password")}</div>
      {text("date_of_birth", "date", "bday")}
      <label>{labels.gender}
        <select value={values.gender} onChange={event => change("gender", event.target.value)}>
          <option value="">Izaberi…</option>
          {genders.map(item => <option key={item} value={item}>{item}</option>)}
        </select>
        {errors.gender && <small className="field-error">{errors.gender}</small>}
      </label>
      <div className="wide">{text("country", "text", "country-name")}</div>
      {text("street", "text", "address-line1")}
      {text("house_number")}
    </div>
    {error && <p role="alert">{error}</p>}
    <button disabled={busy}>{busy ? "Registracija…" : "Registruj se"}</button>
    <p>Već imaš nalog? <Link to="/login">Prijavi se</Link></p>
  </form>
}
