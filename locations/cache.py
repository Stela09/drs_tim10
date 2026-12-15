"""
Keš lokacija i autora u Redis-u (Osoba 2).

Ključevi i TTL:
    cache:popular_locations   lista najpopularnijih lokacija   TTL 300 s
    cache:top_authors         top lista autora                 TTL 300 s

Strategija invalidacije: svaka funkcija koja menja podatke koji utiču na ove
liste (dodavanje, izmena i brisanje lokacije, nova ocena, promena omiljenih)
poziva invalidate_location_caches(). Ključevi se brišu, a sledeći zahtev ih
ponovo izračuna iz baze. TTL služi kao zaštita ako invalidacija ikad zakaže.

Keš vremenske prognoze nije ovde, njega drži Osoba 3.
"""
import json

import redis
from flask import current_app

POPULAR_LOCATIONS_KEY = "cache:popular_locations"
TOP_AUTHORS_KEY = "cache:top_authors"
CACHE_TTL_SECONDS = 300


def invalidate_location_caches():
    """Briše keširane liste. Nikada ne baca izuzetak, da Redis ne sruši zahtev."""
    try:
        current_app.extensions["redis_client"].delete(
            POPULAR_LOCATIONS_KEY,
            TOP_AUTHORS_KEY,
        )
    except redis.exceptions.RedisError:
        current_app.logger.exception("Keš lokacija nije obrisan: Redis nije dostupan.")


def get_cached(key):
    """Vraća keširanu vrednost (JSON) ili None ako je nema ili Redis ne radi."""
    try:
        raw = current_app.extensions["redis_client"].get(key)
    except redis.exceptions.RedisError:
        current_app.logger.exception("Keš nije pročitan: Redis nije dostupan.")
        return None

    if raw is None:
        return None

    try:
        return json.loads(raw)
    except ValueError:
        return None


def set_cached(key, value, ttl=CACHE_TTL_SECONDS):
    """Upisuje vrednost u keš sa TTL-om. Nikada ne baca izuzetak."""
    try:
        current_app.extensions["redis_client"].set(
            key,
            json.dumps(value, ensure_ascii=False),
            ex=ttl,
        )
    except redis.exceptions.RedisError:
        current_app.logger.exception("Keš nije upisan: Redis nije dostupan.")
