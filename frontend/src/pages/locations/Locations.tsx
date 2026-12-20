import { useEffect, useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import LocationCard from "../../components/LocationCard"
import type { FishingLocation, Page } from "../../types/Location"
import { difficulties, waterTypes } from "../../utils/locationLabels"
import "./Locations.css"

const PER_PAGE = 12

export default function Locations() {
  const { user } = useAuth()
  const [items, setItems] = useState<FishingLocation[]>([])
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [message, setMessage] = useState("Učitavanje…")
  const [query, setQuery] = useState("")
  const [waterType, setWaterType] = useState("")
  const [difficulty, setDifficulty] = useState("")
  // Filteri se primenjuju tek na "Traži", da se ne šalje zahtev na svaki otkucani znak.
  const [applied, setApplied] = useState({ q: "", water_type: "", difficulty: "" })

  useEffect(() => {
    const controller = new AbortController()
    setMessage("Učitavanje…")
    const params: Record<string, string | number> = { page, per_page: PER_PAGE }
    if (applied.q) params.q = applied.q
    if (applied.water_type) params.water_type = applied.water_type
    if (applied.difficulty) params.difficulty = applied.difficulty
    apiClient.get<Page<FishingLocation>>("/locations", { params, signal: controller.signal })
      .then(({ data }) => {
        setItems(data.items)
        setTotal(data.total)
        setMessage(data.items.length ? "" : "Nema lokacija za zadate uslove.")
      })
      .catch(err => { if (!controller.signal.aborted) setMessage(errorText(err)) })
    return () => controller.abort()
  }, [page, applied])

  function search(event: FormEvent) {
    event.preventDefault()
    setPage(1)
    setApplied({ q: query.trim(), water_type: waterType, difficulty })
  }

  return <>
    <h1>Ribolovne lokacije</h1>
    <form className="toolbar" onSubmit={search}>
      <label className="grow">Pretraga po nazivu
        <input value={query} onChange={e => setQuery(e.target.value)} placeholder="npr. Dunav" />
      </label>
      <label>Tip vode
        <select value={waterType} onChange={e => setWaterType(e.target.value)}>
          <option value="">Svi</option>
          {Object.entries(waterTypes).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select>
      </label>
      <label>Težina
        <select value={difficulty} onChange={e => setDifficulty(e.target.value)}>
          <option value="">Sve</option>
          {Object.entries(difficulties).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select>
      </label>
      <button type="submit">Traži</button>
      {user?.role === "author" && <Link to="/locations/new" className="button secondary">+ Nova lokacija</Link>}
    </form>

    {message ? <p>{message}</p> : <section>
      {items.map(item => <LocationCard key={item.id} location={item} />)}
    </section>}

    <div className="pager">
      {page > 1 && <button onClick={() => setPage(page - 1)}>Prethodna</button>}
      {page * PER_PAGE < total && <button onClick={() => setPage(page + 1)}>Sledeća</button>}
    </div>
  </>
}
