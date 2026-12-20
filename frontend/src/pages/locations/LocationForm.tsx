import { useEffect, useState, type FormEvent } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import type { LocationDetailData } from "../../types/Location"
import { validateImage } from "../../utils/validation"
import { difficulties, imageSrc, tagNames, waterTypes } from "../../utils/locationLabels"
import "../auth/Forms.css"
import "./Locations.css"

interface FormState {
  name: string
  latitude: string
  longitude: string
  water_type: string
  target_fish: string
  season: string
  time_of_day: string
  recommended_duration_hours: string
  difficulty: string
  recommended_anglers: string
  equipment: string
  technique: string
  tags: string[]
}

const empty: FormState = {
  name: "", latitude: "", longitude: "", water_type: "river", target_fish: "", season: "",
  time_of_day: "", recommended_duration_hours: "", difficulty: "beginner", recommended_anglers: "",
  equipment: "", technique: "", tags: []
}

// Ista pravila kao na serveru (locations/validation.py).
function validate(form: FormState): string {
  if (!form.name.trim()) return "Naziv je obavezan."
  if (form.name.trim().length > 150) return "Naziv može imati najviše 150 znakova."
  const lat = Number(form.latitude)
  if (form.latitude.trim() === "" || Number.isNaN(lat) || lat < -90 || lat > 90) return "Geografska širina mora biti broj od -90 do 90."
  const lon = Number(form.longitude)
  if (form.longitude.trim() === "" || Number.isNaN(lon) || lon < -180 || lon > 180) return "Geografska dužina mora biti broj od -180 do 180."
  if (splitFish(form.target_fish).length === 0) return "Unesi bar jednu ciljnu ribu."
  if (!form.season.trim()) return "Sezona je obavezna."
  if (!form.time_of_day.trim()) return "Doba dana je obavezno."
  const hours = Number(form.recommended_duration_hours)
  if (form.recommended_duration_hours.trim() === "" || Number.isNaN(hours) || hours <= 0 || hours > 168) return "Trajanje mora biti veće od 0 i najviše 168 sati."
  const anglers = Number(form.recommended_anglers)
  if (form.recommended_anglers.trim() === "" || !Number.isInteger(anglers) || anglers < 1 || anglers > 100) return "Broj ribolovaca mora biti ceo broj od 1 do 100."
  if (!form.equipment.trim()) return "Oprema i mamci su obavezni."
  if (!form.technique.trim()) return "Koraci i tehnika su obavezni."
  return ""
}

const splitFish = (value: string) => value.split(",").map(s => s.trim()).filter(Boolean)

export default function LocationForm() {
  const { id } = useParams()
  const editing = id !== undefined
  const { user } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState<FormState>(empty)
  const [currentImage, setCurrentImage] = useState<string | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(editing)
  const [saving, setSaving] = useState(false)
  // Posle prvog uspešnog čuvanja nova lokacija dobija id, pa ponovni pokušaj (npr. samo slike) menja istu lokaciju.
  const [savedId, setSavedId] = useState<string | undefined>(id)

  useEffect(() => {
    if (!editing) return
    apiClient.get<LocationDetailData>("/locations/" + id)
      .then(({ data }) => {
        if (user && data.author.id !== user.id) { setError("Lokaciju može da menja samo njen autor."); return }
        setForm({
          name: data.name, latitude: String(data.latitude), longitude: String(data.longitude),
          water_type: data.water_type, target_fish: data.target_fish.join(", "), season: data.season,
          time_of_day: data.time_of_day, recommended_duration_hours: String(data.recommended_duration_hours),
          difficulty: data.difficulty, recommended_anglers: String(data.recommended_anglers),
          equipment: data.equipment, technique: data.technique, tags: data.tags
        })
        setCurrentImage(data.image_url)
      })
      .catch(err => setError(errorText(err)))
      .finally(() => setLoading(false))
  }, [editing, id, user])

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm(prev => ({ ...prev, [key]: value }))
  const toggleTag = (tag: string) => set("tags", form.tags.includes(tag) ? form.tags.filter(t => t !== tag) : [...form.tags, tag])

  function chooseFile(selected: File | null) {
    setError("")
    if (selected) {
      const problem = validateImage(selected)
      if (problem) { setError(problem); setFile(null); return }
    }
    setFile(selected)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const problem = validate(form)
    if (problem) { setError(problem); return }
    setError("")

    const payload = {
      name: form.name.trim(),
      latitude: Number(form.latitude),
      longitude: Number(form.longitude),
      water_type: form.water_type,
      target_fish: splitFish(form.target_fish),
      season: form.season.trim(),
      time_of_day: form.time_of_day.trim(),
      recommended_duration_hours: Number(form.recommended_duration_hours),
      difficulty: form.difficulty,
      recommended_anglers: Number(form.recommended_anglers),
      equipment: form.equipment.trim(),
      technique: form.technique.trim(),
      tags: form.tags
    }

    setSaving(true)
    let locationId = savedId
    try {
      if (locationId !== undefined) await apiClient.patch("/locations/" + locationId, payload)
      else {
        locationId = String((await apiClient.post("/locations", payload)).data.id)
        setSavedId(locationId)
      }
    } catch (err) {
      setError(errorText(err)); setSaving(false); return
    }

    if (file) {
      try {
        const body = new FormData()
        body.append("image", file)
        await apiClient.post("/locations/" + locationId + "/image", body)
      } catch (err) {
        // Lokacija je već sačuvana; ponovno slanje je menja, a ne pravi novu.
        setSaving(false)
        setError("Lokacija je sačuvana, ali slika nije: " + errorText(err))
        return
      }
    }
    navigate("/locations/" + locationId)
  }

  if (loading) return <p>Učitavanje…</p>

  return <div className="form-card">
    <p><Link to={editing ? "/locations/" + id : "/locations"}>← Nazad</Link></p>
    <h1>{editing ? "Izmena lokacije" : "Nova lokacija"}</h1>
    <form onSubmit={submit} noValidate>
      <div className="form-grid">
        <label className="wide">Naziv
          <input value={form.name} maxLength={150} onChange={e => set("name", e.target.value)} />
        </label>
        <label>Geografska širina
          <input type="number" step="any" value={form.latitude} onChange={e => set("latitude", e.target.value)} placeholder="npr. 44.8125" />
        </label>
        <label>Geografska dužina
          <input type="number" step="any" value={form.longitude} onChange={e => set("longitude", e.target.value)} placeholder="npr. 20.4612" />
        </label>
        <label>Tip vode
          <select value={form.water_type} onChange={e => set("water_type", e.target.value)}>
            {Object.entries(waterTypes).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </label>
        <label>Težina
          <select value={form.difficulty} onChange={e => set("difficulty", e.target.value)}>
            {Object.entries(difficulties).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </label>
        <label className="wide">Ciljna riba (odvoji zarezima)
          <input value={form.target_fish} onChange={e => set("target_fish", e.target.value)} placeholder="šaran, som, štuka" />
        </label>
        <label>Sezona
          <input value={form.season} maxLength={100} onChange={e => set("season", e.target.value)} placeholder="npr. proleće i jesen" />
        </label>
        <label>Doba dana
          <input value={form.time_of_day} maxLength={100} onChange={e => set("time_of_day", e.target.value)} placeholder="npr. zora i sumrak" />
        </label>
        <label>Preporučeno trajanje (sati)
          <input type="number" step="any" min="0" value={form.recommended_duration_hours} onChange={e => set("recommended_duration_hours", e.target.value)} />
        </label>
        <label>Preporučen broj ribolovaca
          <input type="number" step="1" min="1" value={form.recommended_anglers} onChange={e => set("recommended_anglers", e.target.value)} />
        </label>
        <label className="wide">Oprema i mamci
          <textarea value={form.equipment} onChange={e => set("equipment", e.target.value)} />
        </label>
        <label className="wide">Koraci i tehnika
          <textarea value={form.technique} onChange={e => set("technique", e.target.value)} />
        </label>
        <div className="wide">
          <label>Oznake</label>
          <div className="checks">
            {Object.entries(tagNames).map(([value, name]) => <label key={value}>
              <input type="checkbox" checked={form.tags.includes(value)} onChange={() => toggleTag(value)} /> {name}
            </label>)}
          </div>
        </div>
        <label className="wide">Slika lokacije (opciono)
          {currentImage && !file && <img src={imageSrc(currentImage)!} alt="Trenutna slika" style={{ maxWidth: 320 }} />}
          <input type="file" accept="image/jpeg,image/png,image/webp" onChange={e => chooseFile(e.target.files?.[0] ?? null)} />
        </label>
      </div>
      {error && <p role="alert">{error}</p>}
      <button type="submit" disabled={saving}>{saving ? "Čuvam…" : editing ? "Sačuvaj izmene" : "Objavi lokaciju"}</button>
    </form>
  </div>
}
