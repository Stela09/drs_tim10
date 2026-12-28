"""
Poseban proces koji računa ocenu povoljnosti dana za ribolov (isti obrazac
kao email_worker i pdf_worker).

Pokretanje (u zasebnom terminalu, iz foldera projekta):
    python -m workers.score_worker

Engine (weather/service.py preko workers/score_queue.py) stavi dane sa
vremenskim podacima u Redis red, ovaj proces izračuna ocene formulom iz
weather/scoring.py i vrati ih u odgovor-listu zadatka.
"""
import json
import logging
import os
import time

import redis
from dotenv import load_dotenv

from weather.scoring import score_days
from workers.score_queue import (
    HEARTBEAT_KEY, HEARTBEAT_TTL_SECONDS, JOB_MAX_AGE_SECONDS, QUEUE_KEY,
    REPLY_TTL_SECONDS, reply_key,
)

log = logging.getLogger("score_worker")


def beat(client):
    client.set(HEARTBEAT_KEY, "1", ex=HEARTBEAT_TTL_SECONDS)


def process_next(client, wait_seconds=5):
    """Uzima jedan zadatak iz reda. Vraća True ako je obradila zadatak."""
    beat(client)

    item = client.blpop(QUEUE_KEY, timeout=wait_seconds)
    if item is None:
        return False

    try:
        job = json.loads(item[1])
        job_id = job["id"]
        days = job["days"]
        created_at = float(job["created_at"])
    except (ValueError, KeyError, TypeError):
        log.error("Preskačem zadatak neispravnog oblika: %r", item[1][:200])
        return True

    if time.time() - created_at > JOB_MAX_AGE_SECONDS:
        # Engine je već odustao od čekanja i izračunao ocenu sam.
        log.info("Preskačem zastareo zadatak %s.", job_id)
        return True

    try:
        scores = score_days(days)
    except (KeyError, TypeError, ValueError):
        log.exception("Ocena za zadatak %s nije izračunata.", job_id)
        return True  # Engine će posle isteka čekanja izračunati ocenu sam

    key = reply_key(job_id)
    pipe = client.pipeline()
    pipe.rpush(key, json.dumps(scores))
    pipe.expire(key, REPLY_TTL_SECONDS)
    pipe.execute()
    return True


def run():
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("REDIS_URL nije podešen u .env fajlu.")

    client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=15)
    log.info("Score worker pokrenut, čekam zadatke...")

    try:
        while True:
            try:
                process_next(client)
            except redis.exceptions.RedisError:
                log.exception("Redis nije dostupan, pokušavam ponovo za 3s.")
                time.sleep(3)
    except KeyboardInterrupt:
        log.info("Worker zaustavljen.")


if __name__ == "__main__":
    run()
