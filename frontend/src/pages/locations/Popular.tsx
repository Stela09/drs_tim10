import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { apiClient, errorText } from "../../api/apiClient"
import LocationCard from "../../components/LocationCard"
import type { FishingLocation, TopAuthor } from "../../types/Location"
import { imageSrc } from "../../utils/locationLabels"
import "./Locations.css"

export default function Popular() {
  const [locations, setLocations] = useState<FishingLocation[] | null>(null)
  const [authors, setAuthors] = useState<TopAuthor[] | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    apiClient.get<FishingLocation[]>("/locations/popular").then(({ data }) => setLocations(data)).catch(err => setError(errorText(err)))
    apiClient.get<TopAuthor[]>("/authors/top").then(({ data }) => setAuthors(data)).catch(err => setError(errorText(err)))
  }, [])

  return <>
    <h1>Popularno</h1>
    {error && <p role="alert">{error}</p>}
    <div className="two-col">
      <div>
        <h2>Najpopularnije lokacije</h2>
        {locations === null ? <p>Učitavanje…</p>
          : locations.length === 0 ? <p className="muted">Još nema ocenjenih lokacija.</p>
          : <section>{locations.map(location => <LocationCard key={location.id} location={location} />)}</section>}
      </div>
      <div>
        <h2>Najbolji autori</h2>
        {authors === null ? <p>Učitavanje…</p>
          : authors.length === 0 ? <p className="muted">Još nema ocenjenih autora.</p>
          : authors.map((author, index) => <Link key={author.id} to={"/authors/" + author.id} className="card-link">
            <article>
              <div className="person">
                {imageSrc(author.profile_image_url)
                  ? <img className="avatar" src={imageSrc(author.profile_image_url)!} alt="" />
                  : <span className="avatar-fallback">{author.first_name[0]}</span>}
                <div>
                  <strong>{index + 1}. {author.first_name} {author.last_name}</strong>
                  <div className="muted">★ {author.average_rating.toFixed(1)} · {author.ratings_count} ocena · {author.locations_count} lokacija</div>
                </div>
              </div>
            </article>
          </Link>)}
      </div>
    </div>
  </>
}
