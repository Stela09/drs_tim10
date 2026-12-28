import { useCallback, useEffect, useState } from "react"
import { apiClient, errorText } from "../api/apiClient"
import type { Page } from "../types/Location"
import type { CatchEntry } from "../types/Catch"
import { imageSrc } from "../utils/locationLabels"
import { formatDay } from "../utils/catchUtils"
import CatchCard from "./CatchCard"
import CatchForm from "./CatchForm"
import "./Catches.css"

// Dnevnik ulova na stranici lokacije: rekordni ulov, lista i forma za novi ulov.
export default function LocationCatches({ locationId }: { locationId: number }) {
  const [data, setData] = useState<Page<CatchEntry> | null>(null)
  const [record, setRecord] = useState<CatchEntry | null>(null)
  const [page, setPage] = useState(1)
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState("")

  const reload = useCallback(() => {
    return Promise.all([
      apiClient.get<Page<CatchEntry>>("/locations/" + locationId + "/catches", { params: { page, per_page: 10 } }),
      apiClient.get<{ record: CatchEntry | null }>("/locations/" + locationId + "/catches/record")
    ]).then(([list, best]) => { setData(list.data); setRecord(best.data.record); setError("") })
      .catch(err => setError(errorText(err)))
  }, [locationId, page])

  useEffect(() => { reload() }, [reload])

  // Posle brisanja poslednjeg zapisa na strani vraćamo se na prethodnu.
  function changed() {
    if (data && data.items.length === 1 && page > 1) setPage(page - 1)
    else reload()
  }

  const recordImage = imageSrc(record?.image_url)

  return <>
    <h2>Dnevnik ulova {data ? "(" + data.total + ")" : ""}</h2>

    {record && <article className="record">
      <small>★ Rekordni ulov na ovoj lokaciji</small>
      {recordImage && <img src={recordImage} alt={record.species} />}
      <h2>{record.species} · {record.weight_kg} kg</h2>
      <p className="muted">
        {record.length_cm} cm · {formatDay(record.caught_on)} · {record.user.first_name} {record.user.last_name}
      </p>
    </article>}

    <div className="actions">
      <button onClick={() => setShowForm(!showForm)} className={showForm ? "secondary" : ""}>
        {showForm ? "Zatvori formu" : "Zabeleži ulov"}
      </button>
    </div>
    {showForm && <article>
      <h2>Novi ulov</h2>
      <CatchForm locationId={locationId} onSaved={() => { setPage(1); reload() }} />
    </article>}

    {error && <p role="alert">{error}</p>}
    {data && data.items.length === 0 && <p className="muted">Još nema zabeleženih ulova na ovoj lokaciji.</p>}
    {data?.items.map(entry => <CatchCard key={entry.id} entry={entry} onChanged={changed} />)}

    {data && <div className="pager">
      {page > 1 && <button onClick={() => setPage(page - 1)}>Novije</button>}
      {page * data.per_page < data.total && <button onClick={() => setPage(page + 1)}>Starije</button>}
    </div>}
  </>
}
