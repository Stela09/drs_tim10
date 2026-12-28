"""
Klijent za Open-Meteo (https://open-meteo.com), bez API ključa.

fetch_forecast(lat, lon) vraća prognozu u normalizovanom obliku:

    {"current": {"temperature_c", "wind_kmh", "wind_direction_deg", "wind_direction_label",
                 "pressure_hpa"},
     "days": [{"date", "temp_min_c", "temp_max_c", "temp_avg_c", "wind_max_kmh",
               "wind_direction_deg", "wind_direction_label", "pressure_hpa",
               "pressure_trend_hpa", "precip_mm", "precip_probability"}, ...]}

Pritisak je sveden na nivo mora (pressure_msl), da ne zavisi od nadmorske visine
lokacije. Pritisak po danu je srednja vrednost satnih podataka, a "pressure_trend_hpa" je
razlika u odnosu na prethodni dan (zato se traži i jedan dan unazad).

Timeout: REQUEST_TIMEOUT_SECONDS. Greške delimo na dve vrste:
    UpstreamError    API nedostupan, sporo ili vratio neispravan odgovor (kolo se otvara)
    RequestRejected  API odbio NAŠ zahtev (4xx), pa nije kriv za ispad (kolo se ne otvara)
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 5
FORECAST_DAYS = 5

COMPASS = ["S", "SI", "I", "JI", "J", "JZ", "Z", "SZ"]


class UpstreamError(Exception):
    pass


class RequestRejected(Exception):
    pass


def compass_label(degrees):
    """Pravac vetra u stepenima (odakle duva) u oznaku strane sveta: S, SI, I, JI, J, JZ, Z, SZ."""
    return COMPASS[int((degrees % 360) / 45 + 0.5) % 8]


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def build_url(latitude, longitude, days=FORECAST_DAYS):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,wind_speed_10m,wind_direction_10m,pressure_msl",
        "daily": ",".join([
            "temperature_2m_max", "temperature_2m_min", "wind_speed_10m_max",
            "wind_direction_10m_dominant", "precipitation_sum",
            "precipitation_probability_max",
        ]),
        "hourly": "pressure_msl",
        "forecast_days": days,
        "past_days": 1,
        "wind_speed_unit": "kmh",
        "timezone": "auto",
    }
    return OPEN_METEO_URL + "?" + urllib.parse.urlencode(params)


def parse_forecast(raw):
    """Pretvara odgovor Open-Meteo-a u normalizovani oblik. Baca UpstreamError ako je neispravan."""
    try:
        current = raw["current"]
        daily = raw["daily"]
        hourly = raw["hourly"]

        pressure_by_day = {}
        for stamp, value in zip(hourly["time"], hourly["pressure_msl"]):
            value = _number(value)
            if value is not None:
                pressure_by_day.setdefault(stamp[:10], []).append(value)
        pressure_mean = {d: sum(v) / len(v) for d, v in pressure_by_day.items()}

        today = current["time"][:10]
        wind_deg = _number(current["wind_direction_10m"])
        result_current = {
            "temperature_c": _number(current["temperature_2m"]),
            "wind_kmh": _number(current["wind_speed_10m"]),
            "wind_direction_deg": wind_deg,
            "wind_direction_label": compass_label(wind_deg) if wind_deg is not None else None,
            "pressure_hpa": _number(current["pressure_msl"]),
        }

        dates = daily["time"]
        days = []
        for i, date in enumerate(dates):
            if date < today:
                continue  # jučerašnji dan služi samo za izračunavanje trenda pritiska

            t_max = _number(daily["temperature_2m_max"][i])
            t_min = _number(daily["temperature_2m_min"][i])
            wind = _number(daily["wind_speed_10m_max"][i])
            wind_dir = _number(daily["wind_direction_10m_dominant"][i])
            pressure = pressure_mean.get(date)
            if None in (t_max, t_min, wind, pressure):
                continue  # bez ovih podataka ocena nema smisla

            previous = pressure_mean.get(dates[i - 1]) if i > 0 else None
            trend = pressure - previous if previous is not None else 0.0

            days.append({
                "date": date,
                "temp_min_c": round(t_min, 1),
                "temp_max_c": round(t_max, 1),
                "temp_avg_c": round((t_min + t_max) / 2, 1),
                "wind_max_kmh": round(wind, 1),
                "wind_direction_deg": wind_dir,
                "wind_direction_label": compass_label(wind_dir) if wind_dir is not None else None,
                "pressure_hpa": round(pressure, 1),
                "pressure_trend_hpa": round(trend, 1),
                "precip_mm": round(_number(daily["precipitation_sum"][i]) or 0.0, 1),
                "precip_probability": round(_number(daily["precipitation_probability_max"][i]) or 0.0),
            })
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise UpstreamError(f"Neispravan odgovor vremenskog API-ja: {error!r}") from error

    if not days:
        raise UpstreamError("Vremenski API nije vratio nijedan upotrebljiv dan.")

    return {"current": result_current, "days": days}


def fetch_forecast(latitude, longitude, days=FORECAST_DAYS):
    url = build_url(latitude, longitude, days)

    try:
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if 400 <= error.code < 500 and error.code != 429:
            raise RequestRejected(f"Open-Meteo je odbio zahtev (HTTP {error.code}).") from error
        raise UpstreamError(f"Open-Meteo greška (HTTP {error.code}).") from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        # URLError, timeout, prekid veze i neispravan JSON.
        raise UpstreamError(f"Open-Meteo nije dostupan: {error!r}") from error

    return parse_forecast(raw)


if __name__ == "__main__":
    # Brza provera sa pravim API-jem (bez Flask-a i Redis-a):
    #     python -m weather.client 44.82 20.46
    import sys

    lat = float(sys.argv[1]) if len(sys.argv) > 2 else 44.82
    lon = float(sys.argv[2]) if len(sys.argv) > 2 else 20.46
    print(json.dumps(fetch_forecast(lat, lon), indent=2, ensure_ascii=False))
