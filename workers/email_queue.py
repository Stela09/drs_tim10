"""
Strana koja ŠALJE zadatke u red (poziva je Flask, odnosno svi članovi tima).

Upotreba bilo gde u Engine-u:
    from workers.email_queue import send_email_async
    send_email_async("korisnik@mail.com", "Naslov", "Tekst poruke")

Funkcija samo ubaci zadatak u Redis listu i odmah se vrati, pa HTTP zahtev
ne čeka slanje. Samo slanje radi poseban proces (workers/email_worker.py).
"""
import json

import redis
from flask import current_app

QUEUE_KEY = "queue:emails"
FAILED_KEY = "queue:emails:failed"


def send_email_async(to, subject, body):
    """Stavlja imejl u red. Vraća True ako je uspelo, False ako nije.

    Nikada ne baca izuzetak, da problem sa Redis-om ne bi srušio zahtev
    (npr. odluku o zahtevu za autora).
    """
    if not isinstance(to, str) or "@" not in to:
        current_app.logger.warning("Imejl nije stavljen u red: neispravna adresa %r", to)
        return False

    job = json.dumps(
        {"to": to, "subject": subject, "body": body, "attempts": 0},
        ensure_ascii=False,
    )

    try:
        current_app.extensions["redis_client"].rpush(QUEUE_KEY, job)
    except redis.exceptions.RedisError:
        current_app.logger.exception("Imejl nije stavljen u red: Redis nije dostupan.")
        return False

    return True