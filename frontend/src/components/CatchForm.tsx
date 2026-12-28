import { useState, type FormEvent } from "react"
import { apiClient, errorText } from "../api/apiClient"
import type { CatchEntry } from "../types/Catch"
import { validateImage } from "../utils/validation"
import { MAX_LENGTH_CM, MAX_SPECIES, MAX_WEIGHT_KG, localToday, validateCatch } from "../utils/catchUtils"
import "../pages/auth/Forms.css"

interface Props {
  locationId?: number        // za novi ulov
  entry?: CatchEntry         // za izmenu postojećeg
  onSaved: () => void
  onCancel?: () => void
}

// Forma za novi ulov (locationId) ili izmenu postojećeg (entry).
export default function CatchForm({ locationId, entry, onSaved, onCancel }: Props) {
  const [species, setSpecies] = useState(entry?.species ?? "")
  const [weight, setWeight] = useState(entry ? String(entry.weight_kg) : "")
  const [length, setLength] = useState(entry ? String(entry.length_cm) : "")
  const [caughtOn, setCaughtOn] = useState(entry?.caught_on ?? localToday())
  const [file, setFile] = useState<File | null>(null)
  const [fileKey, setFileKey] = useState(0)
  const [message, setMessage] = useState("")
  const [ok, setOk] = useState(false)
  const [sending, setSending] = useState(false)

  function chooseFile(selected: File | null) {
    setMessage("")
    if (selected) {
      const problem = validateImage(selected)
      if (problem) { setOk(false); setMessage(problem); setFile(null); setFileKey(k => k + 1); return }
    }
    setFile(selected)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setMessage("")
    const problem = validateCatch(species, weight, length, caughtOn)
    if (problem) { setOk(false); setMessage(problem); return }

    const body = {
      species: species.trim(), weight_kg: Number(weight), length_cm: Number(length), caught_on: caughtOn
    }
    setSending(true)
    let savedId: number
    try {
      const { data } = entry
        ? await apiClient.patch<CatchEntry>("/catches/" + entry.id, body)
        : await apiClient.post<CatchEntry>("/locations/" + locationId + "/catches", body)
      savedId = data.id
    } catch (err) {
      setOk(false); setMessage(errorText(err)); setSending(false)
      return
    }

    let imageProblem = ""
    if (file) {
      const form = new FormData()
      form.append("image", file)
      try { await apiClient.post("/catches/" + savedId + "/image", form) }
      catch (err) { imageProblem = errorText(err) }
    }

    setSending(false)
    if (!entry) {
      setSpecies(""); setWeight(""); setLength(""); setCaughtOn(localToday())
    }
    setFile(null); setFileKey(k => k + 1)
    if (imageProblem) {
      setOk(false)
      setMessage("Ulov je sačuvan, ali slika nije: " + imageProblem + " Dodaj je kasnije preko izmene ulova.")
    } else {
      setOk(true)
      setMessage(entry ? "Ulov je izmenjen." : "Ulov je zabeležen.")
    }
    onSaved()
  }

  return <form onSubmit={submit} className="form-grid" noValidate>
    <label>Vrsta ribe
      <input value={species} maxLength={MAX_SPECIES} onChange={e => setSpecies(e.target.value)} />
    </label>
    <label>Datum ulova
      <input type="date" value={caughtOn} max={localToday()} onChange={e => setCaughtOn(e.target.value)} />
    </label>
    <label>Težina (kg)
      <input type="number" inputMode="decimal" step="0.01" min="0.01" max={MAX_WEIGHT_KG}
        value={weight} onChange={e => setWeight(e.target.value)} />
    </label>
    <label>Dužina (cm)
      <input type="number" inputMode="decimal" step="0.1" min="0.1" max={MAX_LENGTH_CM}
        value={length} onChange={e => setLength(e.target.value)} />
    </label>
    <label className="wide">Slika ulova (opciono{entry?.image_url ? ", zamenjuje postojeću" : ""})
      <input key={fileKey} type="file" accept="image/jpeg,image/png,image/webp"
        onChange={e => chooseFile(e.target.files?.[0] ?? null)} />
    </label>
    <div className="wide actions">
      <button type="submit" disabled={sending}>
        {sending ? "Čuvam…" : entry ? "Sačuvaj izmene" : "Zabeleži ulov"}
      </button>
      {onCancel && <button type="button" className="secondary" onClick={onCancel} disabled={sending}>Otkaži</button>}
    </div>
    {message && <p className={"wide" + (ok ? " status" : "")} role={ok ? "status" : "alert"}>{message}</p>}
  </form>
}
