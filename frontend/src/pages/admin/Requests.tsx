import { useEffect, useState } from "react"
import { apiClient, errorText } from "../../api/apiClient"
import { connectSocket } from "../../services/socketService"

interface AuthorRequest {
  request_id: number
  first_name: string
  last_name: string
  email: string
}

const path = "/auth/admin/author-requests"

export default function Requests() {
  const [items, setItems] = useState<AuthorRequest[]>([])
  const [message, setMessage] = useState("Učitavanje…")
  const [busy, setBusy] = useState(false)
  const [offline, setOffline] = useState(false)

  async function load() {
    try {
      const { data } = await apiClient.get<AuthorRequest[]>(path)
      setItems(data)
      setMessage(data.length ? "" : "Nema zahteva na čekanju.")
    } catch (err) { setMessage(errorText(err)) }
  }

  useEffect(() => {
    load()
    const socket = connectSocket("/admin")
    socket.on("connect", () => { setOffline(false); load() })
    socket.on("connect_error", () => setOffline(true))
    socket.on("disconnect", () => setOffline(true))
    socket.on("author_request_created", load)
    return () => { socket.removeAllListeners(); socket.disconnect() }
  }, [])

  async function decide(id: number, decision: "approved" | "rejected") {
    const reason = decision === "rejected" ? window.prompt("Razlog odbijanja")?.trim() : undefined
    if (decision === "rejected" && !reason) return
    setBusy(true)
    try {
      await apiClient.post(path + "/" + id + "/decision", { decision, reason })
      await load()
    } catch (err) { setMessage(errorText(err)) }
    finally { setBusy(false) }
  }

  return <>
    <h1>Zahtevi za ulogu autora</h1>
    {offline && <p>Obaveštenja nisu povezana. <button onClick={load}>Osveži</button></p>}
    {message && <p role="status">{message}</p>}
    {items.map(item => <article key={item.request_id}>
      <strong>{item.first_name} {item.last_name}</strong>
      <p>{item.email}</p>
      <button disabled={busy} onClick={() => decide(item.request_id, "approved")}>Odobri</button>
      <button className="danger" disabled={busy} onClick={() => decide(item.request_id, "rejected")}>Odbij</button>
    </article>)}
  </>
}
