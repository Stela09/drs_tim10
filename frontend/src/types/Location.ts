export interface LocationAuthor {
  id: number
  first_name: string
  last_name: string
  profile_image_url: string | null
}

export interface FishingLocation {
  id: number
  name: string
  latitude: number
  longitude: number
  water_type: string
  target_fish: string[]
  season: string
  time_of_day: string
  recommended_duration_hours: number
  difficulty: string
  recommended_anglers: number
  equipment: string
  technique: string
  image_url: string | null
  tags: string[]
  created_at: string
  updated_at: string
  author: LocationAuthor
  average_rating: number | null
  ratings_count: number
  favorites_count: number
}

// Detalj lokacije dodaje šta je trenutni korisnik uradio sa njom.
export interface LocationDetailData extends FishingLocation {
  my_rating: number | null
  is_favorite: boolean
  is_following: boolean
}

export interface Page<T> {
  items: T[]
  page: number
  per_page: number
  total: number
}

export interface LocationComment {
  id: number
  location_id: number
  title: string
  text: string
  image_url: string | null
  created_at: string
  author: LocationAuthor
}

export interface HeaviestCatch {
  id: number
  species: string
  weight_kg: number
  length_cm: number
  caught_on: string
  image_url: string | null
  location_id: number
  location_name: string
  user: { id: number; first_name: string; last_name: string }
}

export interface AuthorProfileData extends LocationAuthor {
  joined_at: string
  locations_count: number
  average_rating: number | null
  ratings_count: number
  heaviest_catch: HeaviestCatch | null
  locations: FishingLocation[]
}

export interface TopAuthor extends LocationAuthor {
  average_rating: number
  ratings_count: number
  locations_count: number
}
