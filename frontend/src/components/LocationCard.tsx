import { Link } from "react-router-dom"
import type { FishingLocation } from "../types/Location"
import { difficulties, imageSrc, ratingText, waterTypes } from "../utils/locationLabels"

export default function LocationCard({ location }: { location: FishingLocation }) {
  const image = imageSrc(location.image_url)
  return <Link to={"/locations/" + location.id} className="card-link">
    <article>
      {image && <img src={image} alt={location.name} />}
      <small>{waterTypes[location.water_type] ?? location.water_type} · {difficulties[location.difficulty] ?? location.difficulty}</small>
      <h2>{location.name}</h2>
      <p className="muted">{location.author.first_name} {location.author.last_name}</p>
      <p className="rating">{ratingText(location.average_rating, location.ratings_count)}</p>
    </article>
  </Link>
}
