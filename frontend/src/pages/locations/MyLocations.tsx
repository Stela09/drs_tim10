import { useEffect, useState } from "react"
import { apiClient, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import LocationCard from "../../components/LocationCard"
import type { FishingLocation, Page } from "../../types/Location"
import "./Locations.css"

type Tab = "favorites" | "following" | "mine"

export default function MyLocations() {
  const { user } = useAuth()
  const [tab, setTab] = useState<Tab>("favorites")
  const [items, setItems] = useState<FishingLocation[] | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    setItems(null)
    setError("")
    const request = tab === "mine"
      ? apiClient.get<Page<FishingLocation>>("/locations", { params: { author_id: user.id, per_page: 100 }, signal: controller.signal }).then(r => r.data.items)
      : apiClient.get<FishingLocation[]>("/locations/" + tab, { signal: controller.signal }).then(r => r.data)
    request.then(setItems).catch(err => { if (!controller.signal.aborted) setError(errorText(err)) })
    return () => controller.abort()
  }, [tab, user])

  const empty: Record<Tab, string> = {
    favorites: "Još nemaš omiljenih lokacija.",
    following: "Ne pratiš nijednu lokaciju.",
    mine: "Još nisi objavio nijednu lokaciju."
  }

  return <>
    <h1>Moje lokacije</h1>
    <div className="tabs">
      <button className={tab === "favorites" ? "on" : ""} onClick={() => setTab("favorites")}>Omiljene</button>
      <button className={tab === "following" ? "on" : ""} onClick={() => setTab("following")}>Praćene</button>
      {user?.role === "author" && <button className={tab === "mine" ? "on" : ""} onClick={() => setTab("mine")}>Objavljene</button>}
    </div>
    {error ? <p role="alert">{error}</p>
      : items === null ? <p>Učitavanje…</p>
      : items.length === 0 ? <p className="muted">{empty[tab]}</p>
      : <section>{items.map(location => <LocationCard key={location.id} location={location} />)}</section>}
  </>
}
