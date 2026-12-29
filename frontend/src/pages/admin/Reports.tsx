import { useEffect, useRef, useState } from "react"
import { apiClient, errorText } from "../../api/apiClient"
import "./Reports.css"

interface Stats {
  total_users: number
  authors: number
  fishermen: number
  total_locations: number | null
}

type Status = "queued" | "processing" | "done" | "failed"
interface Job { report_id: string; status: Status }

export default function Reports() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [statsError, setStatsError] = useState("")
  const [job, setJob] = useState<Job | null>(null)
  const [busy, setBusy] = useState(false)
  const [reportError, setReportError] = useState("")
  const [retry, setRetry] = useState(0)
  const action = useRef<AbortController | null>(null)
  const waiting = job?.status === "queued" || job?.status === "processing"

  useEffect(() => () => action.current?.abort(), [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setStatsError("")
    apiClient.get<Stats>("/admin/stats", { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setStats(data) })
      .catch(err => { if (!controller.signal.aborted) setStatsError(errorText(err)) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [refresh])

  const id = job?.report_id
  useEffect(() => {
    if (!waiting || !id) return
    const controller = new AbortController()
    const { signal } = controller
    const deadline = Date.now() + 60000
    let timer: number

    async function check() {
      try {
        const { data } = await apiClient.get<Job>("/admin/reports/" + id, { signal })
        if (signal.aborted) return
        setJob(data)
        if (data.status === "failed") {
          setReportError("Izrada nije uspela. Pokreni izradu novog izveštaja.")
        } else if (data.status !== "done") {
          if (Date.now() >= deadline) setReportError("Izrada traje duže nego obično.")
          else timer = window.setTimeout(check, 1500)
        }
      } catch (err) {
        if (!signal.aborted) setReportError(errorText(err))
      }
    }
    timer = window.setTimeout(check, 700)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [id, waiting, retry])

  async function run(download: boolean) {
    if (action.current) return
    const controller = new AbortController()
    action.current = controller
    const { signal } = controller
    setBusy(true)
    setReportError("")
    try {
      if (download && id) {
        const { data } = await apiClient.get<Blob>("/admin/reports/" + id + "/download",
          { responseType: "blob", signal })
        if (signal.aborted) return
        if (data.type !== "application/pdf" || !data.size) throw new Error("Neispravan PDF.")
        const url = URL.createObjectURL(data)
        const link = document.createElement("a")
        link.href = url
        link.download = "izvestaj-" + id.slice(0, 8) + ".pdf"
        document.body.appendChild(link)
        link.click()
        link.remove()
        window.setTimeout(() => URL.revokeObjectURL(url), 30000)
      } else {
        const { data } = await apiClient.post<Job>("/admin/reports", null, { signal })
        if (!signal.aborted) setJob(data)
      }
    } catch (err) {
      if (!signal.aborted) setReportError(download
        ? "Preuzimanje nije uspelo. Pokušaj ponovo ili napravi novi izveštaj."
        : errorText(err))
    } finally {
      action.current = null
      if (!signal.aborted) setBusy(false)
    }
  }

  return <div className="reports">
    <div className="reports-heading">
      <h1>Izveštaji</h1>
      <button className="reports-secondary" disabled={loading} onClick={() => setRefresh(n => n + 1)}>
        {loading ? "Učitavanje…" : "Osveži statistiku"}
      </button>
    </div>
    {statsError && <p role="alert">{statsError}</p>}
    {stats && <section className="reports-stats" aria-label="Statistika platforme">
      <article>
        <h2>Korisnici</h2>
        <strong>{stats.total_users}</strong>
        <div>Autori <b>{stats.authors}</b> · Ribolovci <b>{stats.fishermen}</b></div>
      </article>
      <article>
        <h2>Ribolovne lokacije</h2>
        <strong>{stats.total_locations ?? "—"}</strong>
        <div>Ukupno na platformi</div>
      </article>
    </section>}
    <article className="reports-pdf">
      <h2>Izveštaj o autorima i ulovima</h2>
      <p>PDF sadrži pet najbolje ocenjenih autora, najčešće ulovljenu vrstu ribe i ukupan broj ulova.</p>
      <div role="status">
        {!reportError && waiting && (job?.status === "queued" ? "Izveštaj čeka na izradu…" : "Izrada PDF-a je u toku…")}
        {job?.status === "done" && "Izveštaj je spreman za preuzimanje."}
      </div>
      {reportError && <p role="alert">{reportError}</p>}
      <div className="reports-actions">
        {job?.status === "done" && <button disabled={busy} onClick={() => run(true)}>Preuzmi PDF</button>}
        {waiting && reportError && <button onClick={() => { setReportError(""); setRetry(n => n + 1) }}>
          Proveri status
        </button>}
        <button className={job?.status === "done" || (waiting && reportError) ? "reports-secondary" : ""}
          disabled={busy || (waiting && !reportError)} onClick={() => run(false)}>
          {waiting && !reportError ? "Izrada u toku…" : job ? "Generiši novi PDF" : "Generiši PDF"}
        </button>
      </div>
    </article>
  </div>
}
