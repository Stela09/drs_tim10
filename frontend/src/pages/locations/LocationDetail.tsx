import { useCallback, useEffect, useState, type FormEvent } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import { useAuth } from "../../context/AuthContext"
import StarRating from "../../components/StarRating"
import Forecast from "../../components/Forecast"
import LocationCatches from "../../components/LocationCatches"
import type { LocationComment, LocationDetailData, Page } from "../../types/Location"
import { validateImage } from "../../utils/validation"
import { difficulties, formatDate, imageSrc, ratingText, tagNames, waterTypes } from "../../utils/locationLabels"
import "../auth/Forms.css"
import "./Locations.css"

const MAX_TITLE = 150
const MAX_TEXT = 2000

export default function LocationDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [location, setLocation] = useState<LocationDetailData | null>(null)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    return apiClient.get<LocationDetailData>("/locations/" + id)
      .then(({ data }) => { setLocation(data); setError("") })
      .catch(err => setError(errorText(err)))
  }, [id])

  useEffect(() => { setLocation(null); load() }, [load])

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setNotice("")
    try { await action() }
    catch (err) { setNotice(errorText(err)) }
    finally { setBusy(false) }
  }

  const rate = (value: number) => run(async () => {
    const { data } = await apiClient.post("/locations/" + id + "/rating", { value })
    setLocation(prev => prev && { ...prev, ...data })
  })

  const removeRating = () => run(async () => {
    const { data } = await apiClient.delete("/locations/" + id + "/rating")
    setLocation(prev => prev && { ...prev, ...data })
  })

  const toggleFavorite = () => run(async () => {
    const adding = !location?.is_favorite
    const { data } = adding
      ? await apiClient.post("/locations/" + id + "/favorite")
      : await apiClient.delete("/locations/" + id + "/favorite")
    setLocation(prev => prev && { ...prev, is_favorite: data.is_favorite, favorites_count: data.favorites_count })
  })

  const toggleFollow = () => run(async () => {
    const adding = !location?.is_following
    const { data } = adding
      ? await apiClient.post("/locations/" + id + "/follow")
      : await apiClient.delete("/locations/" + id + "/follow")
    setLocation(prev => prev && { ...prev, is_following: data.is_following })
  })

  const remove = () => {
    if (!window.confirm("Da li sigurno želiš da obrišeš lokaciju? Brišu se i svi komentari, ocene i ulovi na njoj.")) return
    return run(async () => {
      await apiClient.delete("/locations/" + id)
      navigate("/locations", { replace: true })
    })
  }

  if (error) return <p role="alert">{error}</p>
  if (!location || !user) return <p>Učitavanje…</p>

  const isOwner = user.role === "author" && user.id === location.author.id
  const image = imageSrc(location.image_url)

  return <>
    <p><Link to="/locations">← Sve lokacije</Link></p>
    {image && <img className="hero" src={image} alt={location.name} />}
    <h1>{location.name}</h1>
    <p>
      Autor: <Link className="underline" to={"/authors/" + location.author.id}>
        {location.author.first_name} {location.author.last_name}</Link>
      {" · "}{ratingText(location.average_rating, location.ratings_count)}
      {" · "}♥ {location.favorites_count}
    </p>
    <div className="chips">
      {location.tags.map(tag => <span key={tag} className="chip">{tagNames[tag] ?? tag}</span>)}
    </div>

    {notice && <p role="alert">{notice}</p>}

    <div className="actions">
      <button onClick={toggleFavorite} disabled={busy} className={location.is_favorite ? "" : "secondary"}>
        {location.is_favorite ? "♥ U omiljenim" : "♡ Dodaj u omiljene"}
      </button>
      <button onClick={toggleFollow} disabled={busy} className={location.is_following ? "" : "secondary"}>
        {location.is_following ? "Pratiš lokaciju" : "Prati lokaciju"}
      </button>
      {isOwner && <>
        <Link to={"/locations/" + location.id + "/edit"} className="button secondary">Izmeni</Link>
        <button onClick={remove} disabled={busy} className="danger-btn">Obriši</button>
      </>}
    </div>

    <article>
      <h2>Tvoja ocena</h2>
      {location.author.id === user.id
        ? <p className="muted">Ne možeš da oceniš sopstvenu lokaciju.</p>
        : <div className="actions">
            <StarRating value={location.my_rating} onChange={rate} disabled={busy} />
            {location.my_rating !== null && <button className="secondary" onClick={removeRating} disabled={busy}>Ukloni ocenu</button>}
          </div>}
    </article>

    <article>
      <h2>O lokaciji</h2>
      <dl className="detail-grid">
        <div><dt>Tip vode</dt><dd>{waterTypes[location.water_type] ?? location.water_type}</dd></div>
        <div><dt>Težina</dt><dd>{difficulties[location.difficulty] ?? location.difficulty}</dd></div>
        <div><dt>Ciljna riba</dt><dd>{location.target_fish.join(", ")}</dd></div>
        <div><dt>Sezona</dt><dd>{location.season}</dd></div>
        <div><dt>Doba dana</dt><dd>{location.time_of_day}</dd></div>
        <div><dt>Preporučeno trajanje</dt><dd>{location.recommended_duration_hours} h</dd></div>
        <div><dt>Preporučen broj ribolovaca</dt><dd>{location.recommended_anglers}</dd></div>
        <div><dt>Koordinate</dt><dd>{location.latitude}, {location.longitude}</dd></div>
      </dl>
      <h2>Oprema i mamci</h2>
      <p style={{ whiteSpace: "pre-wrap" }}>{location.equipment}</p>
      <h2>Koraci i tehnika</h2>
      <p style={{ whiteSpace: "pre-wrap" }}>{location.technique}</p>
      <p className="muted">Objavljeno {formatDate(location.created_at)}</p>
    </article>

    <Forecast locationId={location.id} />

    <LocationCatches locationId={location.id} />

    <Comments locationId={location.id} onPosted={() => run(async () => { await load() })} />
  </>
}

function Comments({ locationId, onPosted }: { locationId: number; onPosted: () => void }) {
  const [data, setData] = useState<Page<LocationComment> | null>(null)
  const [page, setPage] = useState(1)
  const [title, setTitle] = useState("")
  const [text, setText] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [fileKey, setFileKey] = useState(0)
  const [message, setMessage] = useState("")
  const [ok, setOk] = useState(false)
  const [sending, setSending] = useState(false)

  const reload = useCallback(() => {
    return apiClient.get<Page<LocationComment>>("/locations/" + locationId + "/comments", { params: { page, per_page: 10 } })
      .then(({ data }) => setData(data))
      .catch(err => { setOk(false); setMessage(errorText(err)) })
  }, [locationId, page])

  useEffect(() => { reload() }, [reload])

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
    if (!title.trim()) { setOk(false); setMessage("Naslov je obavezan."); return }
    if (!text.trim()) { setOk(false); setMessage("Tekst komentara je obavezan."); return }
    const body = new FormData()
    body.append("title", title.trim())
    body.append("text", text.trim())
    if (file) body.append("image", file)
    setSending(true)
    try {
      await apiClient.post("/locations/" + locationId + "/comments", body)
      setTitle(""); setText(""); setFile(null); setFileKey(k => k + 1)
      setOk(true); setMessage("Komentar je objavljen.")
      if (page === 1) await reload(); else setPage(1)
      onPosted()
    } catch (err) {
      setOk(false); setMessage(errorText(err))
    } finally { setSending(false) }
  }

  return <>
    <h2>Komentari {data ? "(" + data.total + ")" : ""}</h2>
    <article>
      <form onSubmit={submit}>
        <label>Naslov
          <input value={title} maxLength={MAX_TITLE} onChange={e => setTitle(e.target.value)} />
        </label>
        <label>Komentar
          <textarea value={text} maxLength={MAX_TEXT} onChange={e => setText(e.target.value)} />
        </label>
        <label>Slika (opciono)
          <input key={fileKey} type="file" accept="image/jpeg,image/png,image/webp"
            onChange={e => chooseFile(e.target.files?.[0] ?? null)} />
        </label>
        <button type="submit" disabled={sending}>{sending ? "Šaljem…" : "Objavi komentar"}</button>
        {message && <p role={ok ? "status" : "alert"} className={ok ? "status" : undefined}>{message}</p>}
      </form>
    </article>

    {data && data.items.length === 0 && <p className="muted">Još nema komentara.</p>}
    {data?.items.map(comment => <article key={comment.id} className="comment">
      <div className="person">
        <Link to={"/authors/" + comment.author.id}>
          {imageSrc(comment.author.profile_image_url)
            ? <img className="avatar" src={imageSrc(comment.author.profile_image_url)!} alt="" />
            : <span className="avatar-fallback">{comment.author.first_name[0]}</span>}
        </Link>
        <div>
          <strong>{comment.author.first_name} {comment.author.last_name}</strong>
          <div className="muted">{formatDate(comment.created_at)}</div>
        </div>
      </div>
      <h2>{comment.title}</h2>
      <p style={{ whiteSpace: "pre-wrap" }}>{comment.text}</p>
      {comment.image_url && <img src={imageSrc(comment.image_url)!} alt={comment.title} />}
    </article>)}

    {data && <div className="pager">
      {page > 1 && <button onClick={() => setPage(page - 1)}>Novije</button>}
      {page * data.per_page < data.total && <button onClick={() => setPage(page + 1)}>Starije</button>}
    </div>}
  </>
}
