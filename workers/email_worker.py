"""
Strana koja IZVRŠAVA zadatke: poseban proces koji čita imejlove iz Redis reda
i šalje ih preko SMTP-a.

Pokretanje (u drugom terminalu, iz foldera projekta):
    python -m workers.email_worker

Ako SMTP_HOST nije podešen u .env, poruke se samo ispisuju u terminal
(korisno za razvoj, bez pravog slanja).
"""
import json
import logging
import os
import smtplib
import time
from email.message import EmailMessage

import redis
from dotenv import load_dotenv

from workers.email_queue import FAILED_KEY, QUEUE_KEY

MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 12

log = logging.getLogger("email_worker")


def deliver(job):
    """Šalje jedan imejl. Baca izuzetak ako slanje ne uspe."""
    host = os.getenv("SMTP_HOST")

    if not host:
        log.info(
            "[SMTP nije podešen, samo ispis] Za: %s | Naslov: %s\n%s",
            job["to"], job["subject"], job["body"],
        )
        return

    port = int(os.getenv("SMTP_PORT", "2525"))
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("MAIL_FROM", "noreply@ribolov.local")
    use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    message = EmailMessage()
    message["From"] = sender
    message["To"] = job["to"]
    message["Subject"] = job["subject"]
    message.set_content(job["body"])

    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=15)
    else:
        server = smtplib.SMTP(host, port, timeout=15)

    with server:
        if port != 465 and use_tls:
            server.starttls()
        if username:
            server.login(username, password)
        server.send_message(message)

    log.info("Imejl poslat: %s (%s)", job["to"], job["subject"])

    interval = float(os.getenv("SMTP_MIN_INTERVAL", "0"))
    if interval > 0:
        time.sleep(interval)


def process_next(client, wait_seconds=5):
    """Uzima jedan zadatak iz reda i obrađuje ga.

    Vraća True ako je obradila zadatak, False ako je red bio prazan.
    Neuspeli zadatak vraća na kraj reda (do MAX_ATTEMPTS puta), pa ga
    stavlja u listu neuspelih.
    """
    item = client.blpop(QUEUE_KEY, timeout=wait_seconds)
    if item is None:
        return False

    job = json.loads(item[1])

    try:
        deliver(job)
    except Exception as exc:  # slanje može da padne iz mnogo razloga
        job["attempts"] = job.get("attempts", 0) + 1
        payload = json.dumps(job, ensure_ascii=False)

        if job["attempts"] < MAX_ATTEMPTS:
            log.warning("Slanje nije uspelo (%s), pokušaj %d/%d.", exc, job["attempts"], MAX_ATTEMPTS)
            time.sleep(RETRY_DELAY_SECONDS)
            client.rpush(QUEUE_KEY, payload)
        else:
            log.error("Odustajem od imejla za %s: %s", job["to"], exc)
            client.rpush(FAILED_KEY, payload)

    return True


def run():
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("REDIS_URL nije podešen u .env fajlu.")

    client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=15)
    log.info("Imejl worker pokrenut, čekam zadatke...")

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