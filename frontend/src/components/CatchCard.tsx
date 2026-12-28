import { useState } from "react"
import { Link } from "react-router-dom"
import { apiClient, errorText } from "../api/apiClient"
import { useAuth } from "../context/AuthContext"
import type { CatchEntry } from "../types/Catch"
import { imageSrc } from "../utils/locationLabels"
import { formatDay } from "../utils/catchUtils"
import CatchForm from "./CatchForm"

interface Props {
  entry: CatchEntry
  onChanged: () => void
  showLocation?: boolean   // na stranici "Moji ulovi" prikazujemo i lokaciju
}

// Jedan zapis ulova. Izmenu i brisanje vidi samo onaj ko ga je zabeležio.
export default function CatchCard({ entry, onChanged, showLocation }: Props) {
  const { user } = useAuth()
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const mine = user?.id === entry.user.id
  const image = imageSrc(entry.image_url)

  async function remove() {
    if (!window.confirm("Da li sigurno želiš da obrišeš ovaj ulov?")) return
    setBusy(true); setError("")
    try {
      await apiClient.delete("/catches/" + entry.id)
      onChanged()
    } catch (err) {
      setError(errorText(err)); setBusy(false)
    }
  }

  if (editing) return <article>
    <h2>Izmena ulova</h2>
    <CatchForm entry={entry} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); onChanged() }} />
  </article>

  return <article className="catch">
    {image && <img src={image} alt={entry.species} />}
    <h2>{entry.species} · {entry.weight_kg} kg</h2>
    <p className="muted">
      {entry.length_cm} cm · {formatDay(entry.caught_on)} · {entry.user.first_name} {entry.user.last_name}
    </p>
    {showLocation && entry.location_name &&
      <p className="muted">Lokacija: <Link className="underline" to={"/locations/" + entry.location_id}>{entry.location_name}</Link></p>}
    {mine && <div className="actions">
      <button className="secondary" onClick={() => setEditing(true)} disabled={busy}>Izmeni</button>
      <button className="danger-btn" onClick={remove} disabled={busy}>Obriši</button>
    </div>}
    {error && <p role="alert">{error}</p>}
  </article>
}
