"""
Test prognoze: formula, parsiranje Open-Meteo odgovora, circuit breaker, keš,
worker proces i ruta GET /locations/<id>/forecast.

Pokretanje (iz korena projekta, sa pokrenutim docker compose):
    python -B -m tests.test_weather

Spoljni API se NE poziva (zamenjen je lažnim odgovorima), pa test radi i bez
interneta. Skripta sama pravi korisnika i lokaciju, a na kraju briše sve što je
napravila, uključujući svoje Redis ključeve.
"""
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from unittest import mock

from flask_jwt_extended import create_access_token

from app import app
from models import Location, User, db
from weather import client as open_meteo
from weather import service
from weather.circuit_breaker import CLOSED, HALF_OPEN, OPEN, CircuitBreaker
from weather.scoring import WEIGHTS, category_for, score_day, score_days
from workers import score_queue, score_worker

failures = []

LAT, LON = 12.34, 56.78  # izmišljene koordinate, samo za test


def check(name, got, expected):
    ok = got == expected
    if not ok:
        failures.append(name)
    print(f"[{'OK    ' if ok else 'GRESKA'}] {name}: {got!r} (ocekivano {expected!r})")


def raw_response(days=5):
    """Odgovor u obliku koji vraća Open-Meteo (sa jednim danom unazad)."""
    today = date.today()
    dates = [today + timedelta(days=i) for i in range(-1, days)]
    hourly_time, hourly_pressure = [], []
    for index, d in enumerate(dates):
        for hour in range(24):
            hourly_time.append(f"{d.isoformat()}T{hour:02d}:00")
            hourly_pressure.append(1010.0 + index * 2)  # raste 2 hPa dnevno
    return {
        "current": {
            "time": f"{today.isoformat()}T12:00", "temperature_2m": 18.0,
            "wind_speed_10m": 8.0, "wind_direction_10m": 225.0, "pressure_msl": 1012.0,
        },
        "daily": {
            "time": [d.isoformat() for d in dates],
            "temperature_2m_max": [20.0] * len(dates),
            "temperature_2m_min": [12.0] * len(dates),
            "wind_speed_10m_max": [9.0] * len(dates),
            "wind_direction_10m_dominant": [225.0] * len(dates),
            "precipitation_sum": [0.0] * len(dates),
            "precipitation_probability_max": [10] * len(dates),
        },
        "hourly": {"time": hourly_time, "pressure_msl": hourly_pressure},
    }


def good_day(**changes):
    day = {
        "temp_avg_c": 18, "wind_max_kmh": 8, "pressure_hpa": 1015,
        "pressure_trend_hpa": 0, "precip_mm": 0, "precip_probability": 0,
    }
    day.update(changes)
    return day


def test_scoring():
    check("tezine daju 1.0", round(sum(WEIGHTS.values()), 6), 1.0)

    ideal = score_day(good_day())
    check("idealan dan: ocena", ideal["score"], 100)
    check("idealan dan: kategorija", ideal["category"], "povoljni")

    storm = score_day(good_day(
        temp_avg_c=2, wind_max_kmh=55, pressure_hpa=985, pressure_trend_hpa=-12,
        precip_mm=20, precip_probability=100,
    ))
    check("oluja: ocena ispod 15", storm["score"] < 15, True)
    check("oluja: vetar, kisa i pritisak su 0", [storm["breakdown"][k] for k in ("wind", "rain")], [0, 0])
    check("oluja: kategorija", storm["category"], "nepovoljni")

    check("granica 39", category_for(39), "nepovoljni")
    check("granica 40", category_for(40), "umereni")
    check("granica 69", category_for(69), "umereni")
    check("granica 70", category_for(70), "povoljni")

    check("vetar 25 km/h", round(score_day(good_day(wind_max_kmh=25))["breakdown"]["wind"]), 50)
    check("vise vetra = losija ocena",
          score_day(good_day(wind_max_kmh=30))["score"] < score_day(good_day(wind_max_kmh=15))["score"], True)

    windy = score_day(good_day(wind_max_kmh=40, precip_mm=4))
    check("glavni problem: kategorija", windy["category"], "umereni")
    check("glavni problem: tekst", "jak vetar" in windy["recommendation"], True)
    check("breakdown ima 4 dela", sorted(ideal["breakdown"]), ["pressure", "rain", "temp", "wind"])
    check("score_days: broj", len(score_days([good_day(), good_day(wind_max_kmh=30)])), 2)


def test_parsing():
    check("kompas S", open_meteo.compass_label(0), "S")
    check("kompas I", open_meteo.compass_label(90), "I")
    check("kompas JZ", open_meteo.compass_label(225), "JZ")
    check("kompas 350", open_meteo.compass_label(350), "S")

    data = open_meteo.parse_forecast(raw_response())
    check("parsiranje: broj dana", len(data["days"]), 5)
    check("parsiranje: prvi dan je danas", data["days"][0]["date"], date.today().isoformat())
    check("parsiranje: trend pritiska", data["days"][0]["pressure_trend_hpa"], 2.0)
    check("parsiranje: srednja temp.", data["days"][0]["temp_avg_c"], 16.0)
    check("parsiranje: pravac vetra", data["days"][0]["wind_direction_label"], "JZ")
    check("parsiranje: trenutno", data["current"]["pressure_hpa"], 1012.0)

    for name, broken in {
        "prazan odgovor": {},
        "bez daily": {k: v for k, v in raw_response().items() if k != "daily"},
    }.items():
        try:
            open_meteo.parse_forecast(broken)
            got = "nije bacio"
        except open_meteo.UpstreamError:
            got = "UpstreamError"
        check(f"neispravan odgovor ({name})", got, "UpstreamError")


def test_breaker(redis_client):
    breaker = CircuitBreaker(redis_client, "test-cb", failure_threshold=3, recovery_seconds=1)
    redis_client.delete(breaker.key, breaker.probe_key)

    check("kolo: pocetno stanje", breaker.state(), CLOSED)
    breaker.record_failure()
    breaker.record_failure()
    check("kolo: 2 greske, jos zatvoreno", (breaker.state(), breaker.allow_request()), (CLOSED, True))
    breaker.record_failure()
    check("kolo: 3 greske, otvoreno", (breaker.state(), breaker.allow_request()), (OPEN, False))

    time.sleep(1.2)
    check("kolo: posle pauze HALF_OPEN", breaker.state(), HALF_OPEN)
    check("kolo: prvi probni poziv prolazi", breaker.allow_request(), True)
    check("kolo: drugi probni poziv ne prolazi", breaker.allow_request(), False)

    breaker.record_failure()
    check("kolo: neuspeo probni poziv, opet OPEN", breaker.state(), OPEN)

    time.sleep(1.2)
    check("kolo: opet HALF_OPEN", breaker.allow_request(), True)
    breaker.record_success()
    check("kolo: uspeh zatvara", (breaker.state(), breaker.allow_request()), (CLOSED, True))
    redis_client.delete(breaker.key, breaker.probe_key)


def test_service(redis_client):
    parsed = open_meteo.parse_forecast(raw_response())
    key = service.cache_key(LAT, LON)
    cleanup(redis_client)

    # Worker ne radi, pa se ocena racuna lokalno (nema heartbeat-a).
    with mock.patch.object(open_meteo, "fetch_forecast", return_value=parsed) as fetch:
        first = service.get_forecast(redis_client, LAT, LON)
        check("servis: prvi poziv zove API", fetch.call_count, 1)
        check("servis: dostupno, nije stare", (first["available"], first["stale"]), (True, False))
        check("servis: 5 dana", len(first["days"]), 5)
        check("servis: dan ima ocenu", 0 <= first["days"][0]["score"] <= 100, True)
        check("servis: dan ima kategoriju", first["days"][0]["category"] in {"povoljni", "umereni", "nepovoljni"}, True)

        second = service.get_forecast(redis_client, LAT, LON)
        check("servis: drugi poziv iz kesa", fetch.call_count, 1)
        check("servis: kes isti podaci", second["days"], first["days"])

    check("servis: kes ima TTL", 0 < redis_client.ttl(key) <= service.STALE_TTL_SECONDS, True)

    # Kes vise nije svez, a API ne radi: stari podatak uz napomenu.
    age_cache(redis_client, key, 3600)
    with mock.patch.object(open_meteo, "fetch_forecast", side_effect=open_meteo.UpstreamError("pao")) as fetch:
        stale = service.get_forecast(redis_client, LAT, LON)
        check("servis: stari podatak", (stale["available"], stale["stale"]), (True, True))
        check("servis: napomena", "možda nisu aktuelni" in (stale["notice"] or ""), True)

        service.get_forecast(redis_client, LAT, LON)
        service.get_forecast(redis_client, LAT, LON)
        check("servis: 3 greske otvaraju kolo", CircuitBreaker(redis_client, "open-meteo").state(), OPEN)
        calls = fetch.call_count
        again = service.get_forecast(redis_client, LAT, LON)
        check("servis: otvoreno kolo ne zove API", fetch.call_count, calls)
        check("servis: otvoreno kolo, i dalje stari podatak", again["stale"], True)
        check("servis: stanje kola u odgovoru", again["circuit"], OPEN)

    # Nema ni keša, a API ne radi.
    cleanup(redis_client)
    with mock.patch.object(open_meteo, "fetch_forecast", side_effect=open_meteo.UpstreamError("pao")):
        try:
            service.get_forecast(redis_client, LAT, LON)
            got = "nije bacio"
        except service.WeatherUnavailable:
            got = "WeatherUnavailable"
    check("servis: nema ni keša", got, "WeatherUnavailable")

    # 4xx (naš zahtev je loš) ne otvara kolo.
    cleanup(redis_client)
    with mock.patch.object(open_meteo, "fetch_forecast", side_effect=open_meteo.RequestRejected("loš zahtev")):
        for _ in range(4):
            try:
                service.get_forecast(redis_client, LAT, LON)
            except service.WeatherUnavailable:
                pass
    check("servis: 4xx ne otvara kolo", CircuitBreaker(redis_client, "open-meteo").state(), CLOSED)
    cleanup(redis_client)


def test_worker(redis_client):
    redis_client.delete(score_queue.QUEUE_KEY, score_queue.HEARTBEAT_KEY)
    days = [good_day(), good_day(wind_max_kmh=35, precip_mm=6)]
    expected = score_days(days)

    check("worker: nije pokrenut", score_queue.worker_alive(redis_client), False)
    check("worker nije pokrenut: lokalna ocena", score_queue.request_scores(redis_client, days), expected)

    processed = []

    def run_worker():
        for _ in range(3):
            processed.append(score_worker.process_next(redis_client, wait_seconds=1))

    score_worker.beat(redis_client)
    check("worker: otkucaj upisan", score_queue.worker_alive(redis_client), True)

    thread = threading.Thread(target=run_worker)
    thread.start()
    result = score_queue.request_scores(redis_client, days)
    thread.join()
    check("worker: ocena stigla iz procesa", result, expected)
    check("worker: obradio zadatak", True in processed, True)
    check("worker: red je prazan", redis_client.llen(score_queue.QUEUE_KEY), 0)

    # Otkucaj postoji, ali worker ne odgovara (npr. zakucao): posle čekanja se računa lokalno.
    score_worker.beat(redis_client)
    started = time.time()
    fallback = score_queue.request_scores(redis_client, days, wait_seconds=1)
    check("worker ne odgovara: lokalna ocena", fallback, expected)
    check("worker ne odgovara: čekalo ~1s", 0.9 <= time.time() - started < 3, True)
    redis_client.delete(score_queue.QUEUE_KEY, score_queue.HEARTBEAT_KEY)


def test_route(redis_client):
    suffix = uuid.uuid4().hex[:8]
    client = app.test_client()
    user_id = location_id = None
    parsed = open_meteo.parse_forecast(raw_response())
    cleanup(redis_client)

    try:
        with app.app_context():
            user = User(
                first_name="Test", last_name="Korisnik", email=f"prognoza-{suffix}@example.invalid",
                password_hash="nije-za-login", date_of_birth=date(1990, 1, 1), gender="test",
                country="Serbia", street="Testna", house_number="1", role="author",
            )
            db.session.add(user)
            db.session.commit()
            user_id = user.id

            location = Location(
                author_id=user.id, name="Prognoza test", latitude=LAT, longitude=LON,
                water_type="river", target_fish=["saran"], season="leto", time_of_day="zora",
                recommended_duration_hours=3, difficulty="beginner", recommended_anglers=2,
                equipment="stap", technique="plovak", tags=[],
            )
            db.session.add(location)
            db.session.commit()
            location_id = location.id
            headers = {"Authorization": "Bearer " + create_access_token(identity=str(user.id))}

        url = f"/locations/{location_id}/forecast"
        check("ruta: bez tokena", client.get(url).status_code, 401)
        check("ruta: nepoznata lokacija", client.get("/locations/999999999/forecast", headers=headers).status_code, 404)

        with mock.patch.object(open_meteo, "fetch_forecast", return_value=parsed):
            r = client.get(url, headers=headers)
        body = r.get_json()
        check("ruta: 200", r.status_code, 200)
        check("ruta: lokacija", body["location"]["id"], location_id)
        check("ruta: 5 dana", len(body["days"]), 5)
        check("ruta: nije stare", (body["available"], body["stale"], body["notice"]), (True, False, None))
        check("ruta: polja dana", sorted(body["days"][0]) == sorted([
            "date", "temp_min_c", "temp_max_c", "temp_avg_c", "wind_max_kmh", "wind_direction_deg",
            "wind_direction_label", "pressure_hpa", "pressure_trend_hpa", "precip_mm",
            "precip_probability", "score", "category", "recommendation", "breakdown",
        ]), True)

        # API ne radi, ali ima keša: 200 sa napomenom.
        age_cache(redis_client, service.cache_key(LAT, LON), 3600)
        with mock.patch.object(open_meteo, "fetch_forecast", side_effect=open_meteo.UpstreamError("pao")):
            r = client.get(url, headers=headers)
            check("ruta: API pao, ima keša", (r.status_code, r.get_json()["stale"]), (200, True))

            # API ne radi i nema keša: 503, a ostatak stranice (lokacija) radi.
            cleanup(redis_client)
            r = client.get(url, headers=headers)
            check("ruta: nema keša, 503", r.status_code, 503)
            check("ruta: 503 telo", r.get_json()["available"], False)
            check("ruta: lokacija i dalje radi", client.get(f"/locations/{location_id}", headers=headers).status_code, 200)
    finally:
        with app.app_context():
            if location_id is not None:
                db.session.execute(db.delete(Location).where(Location.id == location_id))
            if user_id is not None:
                db.session.execute(db.delete(User).where(User.id == user_id))
            db.session.commit()
        cleanup(redis_client)


def age_cache(redis_client, key, seconds):
    import json
    entry = json.loads(redis_client.get(key))
    entry["fetched_at"] -= seconds
    redis_client.set(key, json.dumps(entry), ex=service.STALE_TTL_SECONDS)


def cleanup(redis_client):
    redis_client.delete(service.cache_key(LAT, LON), "cb:open-meteo", "cb:open-meteo:probe")


def main():
    with app.app_context():
        redis_client = app.extensions["redis_client"]

    try:
        test_scoring()
        test_parsing()
        test_breaker(redis_client)
        test_service(redis_client)
        test_worker(redis_client)
        test_route(redis_client)
    finally:
        cleanup(redis_client)

    print()
    if failures:
        print(f"Palo je {len(failures)} provera: {failures}")
        raise SystemExit(1)
    print("Sve provere su prosle.")


if __name__ == "__main__":
    main()
