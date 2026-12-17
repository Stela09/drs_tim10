import { useEffect, useState } from "react"
import { apiClient, baseURL, errorText } from "../../api/apiClient"

interface FishingLocation {
  id: number
  name: string
  water_type: string
  image_url: string | null
  author: { first_name: string; last_name: string }
}

export default function Locations() {
  const [items, setItems] = useState<FishingLocation[]>([])
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [message, setMessage] = useState("Učitavanje…")

  useEffect(() => {
    const controller = new AbortController()
    setMessage("Učitavanje…")
    apiClient.get("/locations", { params: { page, per_page: 12 }, signal: controller.signal })
      .then(({ data }) => {
        setItems(data.items)
        setTotal(data.total)
        setMessage(data.items.length ? "" : "Još nema lokacija.")
      }).catch(err => { if (!controller.signal.aborted) setMessage(errorText(err)) })
    return () => controller.abort()
  }, [page])

  return <>
    <h1>Ribolovne lokacije</h1>
    {message ? <p>{message}</p> : <section>
      {items.map(item => <article key={item.id}>
        {item.image_url && <img src={new URL(item.image_url, baseURL).href} alt={item.name} />}
        <small>{item.water_type}</small>
        <h2>{item.name}</h2>
        {item.author.first_name} {item.author.last_name}
      </article>)}
    </section>}
    {page > 1 && <button onClick={() => setPage(page - 1)}>Prethodna</button>}
    {page * 12 < total && <button onClick={() => setPage(page + 1)}>Sledeća</button>}
  </>
}
