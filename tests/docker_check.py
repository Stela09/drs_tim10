"""Provera pokrenutog Compose okruženja (full ili LAN), iz Engine kontejnera."""
import json
import os
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from app import app
from models import db
from workers import report_queue, score_queue


def check_score(client):
    # Direktan upit da lokalno računanje u Engine-u ne bi sakrilo kvar workera.
    key = uuid.uuid4().hex
    day = dict(temp_avg_c=18, wind_max_kmh=5, pressure_hpa=1015,
               pressure_trend_hpa=0, precip_mm=0, precip_probability=0)
    days = [day, dict(day, wind_max_kmh=40), dict(day, temp_avg_c=29)]
    job = dict(id=key, created_at=time.time(), days=days)
    client.rpush(score_queue.QUEUE_KEY, json.dumps(job))
    reply = client.blpop(score_queue.reply_key(key), timeout=10)
    if not reply or [item["score"] for item in json.loads(reply[1])] != [100, 70, 94]:
        raise RuntimeError("Score worker nije vratio očekivanu ocenu.")
    print("OK - score worker (3 dana, ispravan redosled)")


def check_pdf(client):
    key = uuid.uuid4().hex
    path = Path(report_queue.report_path(key))
    report_queue.enqueue_report(client, key, "docker-check")
    for _ in range(60):
        info = report_queue.get_report_status(client, key) or {}
        if info.get("status") in ("failed", "done"):
            try:
                if info["status"] == "failed":
                    raise RuntimeError(info.get("error") or "PDF nije napravljen.")
                with path.open("rb") as pdf:
                    if pdf.read(5) != b"%PDF-":
                        raise RuntimeError("Neispravan PDF.")
                print("OK - PDF worker i zajednički folder")
            finally:
                path.unlink(missing_ok=True)
                client.delete(report_queue.status_key(key))
            return
        time.sleep(0.25)
    raise RuntimeError("PDF worker nije odgovorio za 15 sekundi.")


def main():
    frontend = os.environ["CLIENT_URL"] if os.getenv("DRS_CLIENT_IP") else "http://frontend"
    with urlopen(frontend.rstrip("/") + "/login", timeout=5) as response:
        if b'id="root"' not in response.read():
            raise RuntimeError("Nije učitana React stranica.")
    origin = os.environ["CLIENT_URL"]
    request = Request("http://engine:5000/auth/login", method="OPTIONS",
                      headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    with urlopen(request, timeout=5) as response:
        if response.headers.get("Access-Control-Allow-Origin") != origin:
            raise RuntimeError("Proveri CLIENT_URL i CORS.")
    print("OK - frontend, Engine i CORS")
    with app.app_context():
        db.session.execute(db.text("SELECT version_num FROM alembic_version")).one()
    client = app.extensions["redis_client"]
    client.ping()
    print("OK - PostgreSQL, Alembic i Redis")
    check_score(client)
    check_pdf(client)


if __name__ == "__main__":
    main()
