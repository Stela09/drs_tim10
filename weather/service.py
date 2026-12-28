"""
Prognoza za lokaciju: keš u Redis-u + timeout + circuit breaker + ocena u workeru.

Redis ključ i TTL:
    weather:<lat>:<lon>   (koordinate zaokružene na 2 decimale, oko 1 km)
    vrednost: {"fetched_at": <epoch>, "current": {...}, "days": [...sa ocenama...]}
    ključ živi STALE_TTL_SECONDS (24h), a "svež" je FRESH_TTL_SECONDS (30 min)

Odluka pri svakom zahtevu:
    1. keš mlađi od 30 min               -> vrati ga, bez poziva API-ja
    2. inače, ako kolo dozvoljava         -> pozovi API (timeout 5 s), oceni dane, upiši u keš
    3. API nije uspeo (ili je kolo OPEN)  -> ako u kešu ima ičega, vrati to uz "stale": true
                                             i napomenu da podatak možda nije aktuelan
    4. nema ni keša                       -> WeatherUnavailable ("prognoza nije dostupna")

Podaci iz keša se NE brišu kad prođe svežina nego tek posle 24h, upravo da bi
imali šta da prikažu kad API ne radi.
"""
import json
import logging
import time
from datetime import datetime, timezone

import redis

from weather import client as open_meteo
from weather.circuit_breaker import CircuitBreaker
from workers.score_queue import request_scores

log = logging.getLogger(__name__)

FRESH_TTL_SECONDS = 30 * 60
STALE_TTL_SECONDS = 24 * 60 * 60

STALE_NOTICE = "Prikazani podaci možda nisu aktuelni (poslednje osvežavanje: {when} UTC)."


class WeatherUnavailable(Exception):
    pass


def cache_key(latitude, longitude):
    return f"weather:{round(latitude, 2)}:{round(longitude, 2)}"


def _read_cache(redis_client, key):
    try:
        raw = redis_client.get(key)
    except redis.exceptions.RedisError:
        log.warning("Keš prognoze nije pročitan: Redis nije dostupan.")
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def _write_cache(redis_client, key, entry):
    try:
        redis_client.set(key, json.dumps(entry), ex=STALE_TTL_SECONDS)
    except redis.exceptions.RedisError:
        log.warning("Keš prognoze nije upisan: Redis nije dostupan.")


def _fetch_and_score(redis_client, latitude, longitude):
    data = open_meteo.fetch_forecast(latitude, longitude)
    scores = request_scores(redis_client, data["days"])
    days = [{**day, **score} for day, score in zip(data["days"], scores)]
    return {"fetched_at": time.time(), "current": data["current"], "days": days}


def _payload(entry, stale, breaker_state):
    fetched = datetime.fromtimestamp(entry["fetched_at"], tz=timezone.utc)
    return {
        "available": True,
        "stale": stale,
        "notice": STALE_NOTICE.format(when=fetched.strftime("%d.%m.%Y. %H:%M")) if stale else None,
        "fetched_at": fetched.isoformat(),
        "current": entry["current"],
        "days": entry["days"],
        "circuit": breaker_state,
    }


def get_forecast(redis_client, latitude, longitude):
    """Vraća rečnik spreman za JSON ili baca WeatherUnavailable."""
    key = cache_key(latitude, longitude)
    breaker = CircuitBreaker(redis_client, "open-meteo")

    cached = _read_cache(redis_client, key)
    if cached and time.time() - cached["fetched_at"] < FRESH_TTL_SECONDS:
        return _payload(cached, stale=False, breaker_state=breaker.state())

    if breaker.allow_request():
        try:
            entry = _fetch_and_score(redis_client, latitude, longitude)
        except open_meteo.UpstreamError as error:
            breaker.record_failure()
            log.warning("Open-Meteo nije uspeo (%s), stanje kola: %s", error, breaker.state())
        except open_meteo.RequestRejected as error:
            log.error("%s", error)
        else:
            breaker.record_success()
            _write_cache(redis_client, key, entry)
            return _payload(entry, stale=False, breaker_state=breaker.state())

    if cached:
        return _payload(cached, stale=True, breaker_state=breaker.state())

    raise WeatherUnavailable("Prognoza trenutno nije dostupna.")
