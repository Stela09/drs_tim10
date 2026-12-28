import { useCallback, useEffect, useState } from "react"
import { apiClient, errorText } from "../../api/apiClient"
import CatchCard from "../../components/CatchCard"
import type { CatchEntry } from "../../types/Catch"
import "../../components/Catches.css"

// Moji ulovi, preko svih lokacija. Svaki zapis može da se izmeni ili obriše.
export default function MyCatches() {
  const [items, setItems] = useState<CatchEntry[] | null>(null)
  const [error, setError] = useState("")

  const load = useCallback(() => {
    return apiClient.get<{ items: CatchEntry[] }>("/catches/mine")
      .then(({ data }) => { setItems(data.items); setError("") })
      .catch(err => setError(errorText(err)))
  }, [])

  useEffect(() => { load() }, [load])

  return <>
    <h1>Moji ulovi</h1>
    <p className="muted">Ulov zabeležiš na stranici lokacije, u delu "Dnevnik ulova".</p>
    {error ? <p role="alert">{error}</p>
      : items === null ? <p>Učitavanje…</p>
      : items.length === 0 ? <p className="muted">Još nemaš zabeleženih ulova.</p>
      : <section>{items.map(entry => <CatchCard key={entry.id} entry={entry} onChanged={load} showLocation />)}</section>}
  </>
}
