"""
Poseban proces koji pravi PDF izveštaje (isti obrazac kao email_worker).

Pokretanje (u zasebnom terminalu, iz foldera projekta):
    python -m workers.pdf_worker

Tok: admin pozove POST /admin/reports, Flask stavi id u Redis red i odmah
vrati 202. Ovaj proces uzme id, napravi PDF u REPORTS_DIR i upiše status
"done" (ili "failed" sa porukom). Admin proverava GET /admin/reports/<id>
i preuzima fajl sa GET /admin/reports/<id>/download.
"""
import logging
import os
import time

import redis
from dotenv import load_dotenv

from workers.report_data import collect_report_data
from workers.report_pdf import build_pdf
from workers.report_queue import (
    QUEUE_KEY, is_valid_report_id, now_iso, report_path, reports_dir, status_key,
)

log = logging.getLogger("pdf_worker")


def generate(client, report_id):
    key = status_key(report_id)
    client.hset(key, "status", "processing")

    try:
        data = collect_report_data()

        os.makedirs(reports_dir(), exist_ok=True)
        final_path = report_path(report_id)
        tmp_path = final_path + ".tmp"

        build_pdf(data, tmp_path)
        # Fajl postaje vidljiv tek kad je potpuno napisan.
        os.replace(tmp_path, final_path)
    except Exception as exc:  # izveštaj može da padne iz mnogo razloga
        log.exception("Izveštaj %s nije napravljen.", report_id)
        client.hset(key, mapping={"status": "failed", "error": str(exc), "finished_at": now_iso()})
        return

    client.hset(key, mapping={"status": "done", "finished_at": now_iso()})
    log.info("Izveštaj gotov: %s", final_path)


def process_next(client, wait_seconds=5):
    """Uzima jedan zadatak iz reda. Vraća True ako je obradila zadatak."""
    item = client.blpop(QUEUE_KEY, timeout=wait_seconds)
    if item is None:
        return False

    report_id = item[1]
    if not is_valid_report_id(report_id):
        log.error("Preskačem zadatak sa neispravnim id-jem: %r", report_id)
        return True

    generate(client, report_id)
    return True


def run():
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("REDIS_URL nije podešen u .env fajlu.")

    client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=15)
    log.info("PDF worker pokrenut, čekam zadatke...")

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
