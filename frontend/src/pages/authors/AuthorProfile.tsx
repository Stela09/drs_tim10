import { useEffect, useState } from "react"
import { Link, useParams } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import LocationCard from "../../components/LocationCard"
import type { AuthorProfileData } from "../../types/Location"
import { formatDate, imageSrc } from "../../utils/locationLabels"
import "../locations/Locations.css"

export default function AuthorProfile() {
  const { id } = useParams()
  const [author, setAuthor] = useState<AuthorProfileData | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    setAuthor(null)
    setError("")
    apiClient.get<AuthorProfileData>("/authors/" + id)
      .then(({ data }) => setAuthor(data))
      .catch(err => setError(errorText(err)))
  }, [id])

  if (error) return <p role="alert">{error}</p>
  if (!author) return <p>Učitavanje…</p>

  const photo = imageSrc(author.profile_image_url)
  const catchInfo = author.heaviest_catch

  return <>
    <article>
      <div className="person">
        {photo
          ? <img className="avatar" src={photo} alt="" />
          : <span className="avatar-fallback">{author.first_name[0]}</span>}
        <div>
          <h1 style={{ margin: 0 }}>{author.first_name} {author.last_name}</h1>
          <span className="muted">Na platformi od {formatDate(author.joined_at)}</span>
        </div>
      </div>
      <div className="stat-row">
        <div><strong>{author.locations_count}</strong>lokacija</div>
        <div>
          <strong>{author.average_rating === null ? "—" : "★ " + author.average_rating.toFixed(1)}</strong>
          prosečna ocena{author.ratings_count > 0 && " (" + author.ratings_count + ")"}
        </div>
        <div>
          <strong>{catchInfo ? catchInfo.weight_kg + " kg" : "—"}</strong>
          {catchInfo
            ? <>najveći ulov: {catchInfo.species}, <Link className="underline" to={"/locations/" + catchInfo.location_id}>{catchInfo.location_name}</Link></>
            : "najveći ulov"}
        </div>
      </div>
    </article>

    <h2>Lokacije autora</h2>
    {author.locations.length === 0
      ? <p className="muted">Autor još nije objavio nijednu lokaciju.</p>
      : <section>{author.locations.map(location => <LocationCard key={location.id} location={location} />)}</section>}
  </>
}
