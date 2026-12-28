import { useEffect, useState } from "react"
import axios from "axios"
import { apiClient, errorText } from "../api/apiClient"
import type { ForecastData, ForecastDay } from "../types/Catch"
import { breakdownLabels, categoryNames } from "../utils/catchUtils"
import "./Forecast.css"

function trendArrow(trend: number): string {
  return trend > 1 ? "↑" : trend < -1 ? "↓" : "→"
}

function dayLabel(date: string): string {
  return new Date(date + "T00:00:00").toLocaleDateString("sr-Latn-RS", { weekday: "short", day: "numeric", month: "numeric" })
}

// Ako prognoza nije dostupna, server vraća 503 sa porukom. Ostatak stranice radi normalno.
function forecastError(err: unknown): string {
  if (axios.isAxiosError(err) && err.response?.status === 503 && err.response.data?.error) return err.response.data.error
  return errorText(err)
}

function Day({ day }: { day: ForecastDay }) {
  return <article className={"forecast-day " + day.category}>
    <small>{dayLabel(day.date)}</small>
    <p className="score"><strong>{day.score}</strong><span>/100</span></p>
    <span className={"badge " + day.category}>{categoryNames[day.category]}</span>
    <dl className="facts">
      <div><dt>Temperatura</dt><dd>{Math.round(day.temp_min_c)}° / {Math.round(day.temp_max_c)}°C</dd></div>
      <div><dt>Vetar</dt><dd>{Math.round(day.wind_max_kmh)} km/h {day.wind_direction_label ?? ""}</dd></div>
      <div><dt>Pritisak</dt><dd>{Math.round(day.pressure_hpa)} hPa {trendArrow(day.pressure_trend_hpa)}</dd></div>
      <div><dt>Padavine</dt><dd>{day.precip_mm} mm ({day.precip_probability}%)</dd></div>
    </dl>
    <p className="muted">{day.recommendation}</p>
    <details>
      <summary>Kako je izračunato</summary>
      {(Object.keys(breakdownLabels) as (keyof typeof breakdownLabels)[]).map(key =>
        <div key={key} className="part">
          <span>{breakdownLabels[key]}</span>
          <span className="bar" role="img" aria-label={day.breakdown[key] + " od 100"}>
            <span style={{ width: day.breakdown[key] + "%" }} />
          </span>
          <span>{day.breakdown[key]}</span>
        </div>)}
    </details>
  </article>
}

// Prognoza za 5 dana sa ocenom povoljnosti ribolova.
export default function Forecast({ locationId }: { locationId: number }) {
  const [data, setData] = useState<ForecastData | null>(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError(""); setLoading(true)
    apiClient.get<ForecastData>("/locations/" + locationId + "/forecast", { signal: controller.signal })
      .then(r => setData(r.data))
      .catch(err => { if (!controller.signal.aborted) setError(forecastError(err)) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [locationId])

  return <>
    <h2>Prognoza za ribolov</h2>
    {loading && <p className="muted">Učitavanje prognoze…</p>}
    {error && <article><p className="muted">{error}</p></article>}
    {data && <>
      {data.stale && data.notice && <p className="warning" role="status">{data.notice}</p>}
      <article className="forecast-current">
        <small>Trenutno stanje</small>
        <div className="stat-row">
          {data.current.temperature_c !== null && <div><strong>{Math.round(data.current.temperature_c)}°C</strong>temperatura</div>}
          {data.current.wind_kmh !== null && <div><strong>{Math.round(data.current.wind_kmh)} km/h</strong>vetar {data.current.wind_direction_label ?? ""}</div>}
          {data.current.pressure_hpa !== null && <div><strong>{Math.round(data.current.pressure_hpa)} hPa</strong>pritisak</div>}
        </div>
      </article>
      <section className="forecast-days">{data.days.map(day => <Day key={day.date} day={day} />)}</section>
    </>}
  </>
}
