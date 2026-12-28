"""
Strana koja ŠALJE zadatke za ocenu povoljnosti (poziva je Engine).

    from workers.score_queue import request_scores
    scores = request_scores(redis_client, days)     # lista rečnika, isti redosled kao days

Tok: Engine stavi zadatak u Redis listu "queue:forecast_scores" i čeka odgovor u
listi "queue:forecast_scores:reply:<id>". Ocenu računa poseban proces
(workers/score_worker.py). Worker na svakih par sekundi upisuje "otkucaj"
(ključ sa TTL-om), pa Engine zna da li worker radi. Ako ne radi, ili ne odgovori
na vreme, ocena se izračuna u samom Engine-u, da prognoza ne bi otkazala.
"""
import json
import logging
import time
import uuid

import redis

from weather.scoring import score_days

log = logging.getLogger(__name__)

QUEUE_KEY = "queue:forecast_scores"
REPLY_PREFIX = "queue:forecast_scores:reply:"
HEARTBEAT_KEY = "worker:forecast_scores:alive"

HEARTBEAT_TTL_SECONDS = 15
REPLY_WAIT_SECONDS = 3
REPLY_TTL_SECONDS = 60
JOB_MAX_AGE_SECONDS = 30


def reply_key(job_id):
    return f"{REPLY_PREFIX}{job_id}"


def worker_alive(client):
    try:
        return client.exists(HEARTBEAT_KEY) > 0
    except redis.exceptions.RedisError:
        return False


def request_scores(client, days, wait_seconds=REPLY_WAIT_SECONDS):
    """Vraća ocene za dane. Koristi worker ako radi, a inače računa lokalno."""
    if worker_alive(client):
        job_id = uuid.uuid4().hex
        job = json.dumps({"id": job_id, "created_at": time.time(), "days": days})

        try:
            client.rpush(QUEUE_KEY, job)
            reply = client.blpop(reply_key(job_id), timeout=wait_seconds)
        except redis.exceptions.RedisError:
            log.warning("Ocena povoljnosti: Redis greška, računam lokalno.")
            reply = None

        if reply is not None:
            return json.loads(reply[1])

        log.warning("Ocena povoljnosti: worker nije odgovorio na vreme, računam lokalno.")
    else:
        log.warning("Ocena povoljnosti: worker nije pokrenut, računam lokalno.")

    return score_days(days)
