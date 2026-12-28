export interface CatchUser {
  id: number
  first_name: string
  last_name: string
  profile_image_url: string | null
}

export interface CatchEntry {
  id: number
  location_id: number
  location_name?: string   // samo u /catches/mine
  species: string
  weight_kg: number
  length_cm: number
  caught_on: string        // GGGG-MM-DD
  image_url: string | null
  created_at: string
  user: CatchUser
}

export type Category = "povoljni" | "umereni" | "nepovoljni"

export interface ForecastDay {
  date: string
  temp_min_c: number
  temp_max_c: number
  temp_avg_c: number
  wind_max_kmh: number
  wind_direction_deg: number | null
  wind_direction_label: string | null
  pressure_hpa: number
  pressure_trend_hpa: number
  precip_mm: number
  precip_probability: number
  score: number
  category: Category
  recommendation: string
  breakdown: { wind: number; pressure: number; rain: number; temp: number }
}

export interface ForecastCurrent {
  temperature_c: number | null
  wind_kmh: number | null
  wind_direction_deg: number | null
  wind_direction_label: string | null
  pressure_hpa: number | null
}

export interface ForecastData {
  available: true
  stale: boolean
  notice: string | null
  fetched_at: string
  current: ForecastCurrent
  days: ForecastDay[]
  circuit: string
}
