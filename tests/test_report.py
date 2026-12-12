"""
Test PDF izveštaja preko Flask test klijenta (bez Postman-a).

Pokretanje (iz foldera projekta, sa pokrenutim docker compose):
    .\\.venv\\Scripts\\python.exe -B test_report.py

Skripta sama pravi admina i ribolovca, traži izveštaj, obradi ga (ili ga obradi
pdf_worker ako je pokrenut), proveri preuzeti PDF i na kraju obriše sve što je
napravila (korisnike, Redis ključ i PDF fajl).
"""
import os
import time
import uuid
from datetime import date

from flask_jwt_extended import create_access_token

from app import app
from models import User, db
from workers import pdf_worker
from workers.report_queue import report_path, status_key

failures = []


def check(name, got, expected):
    ok = got == expected
    if not ok:
        failures.append(name)
    print(f"[{'OK    ' if ok else 'GRESKA'}] {name}: {got!r} (ocekivano {expected!r})")


def make_user(email, role):
    user = User(
        first_name="Test", last_name="Korisnik", email=email, password_hash="nije-za-login",
        date_of_birth=date(1990, 1, 1), gender="test", country="Serbia",
        street="Testna", house_number="1", role=role,
    )
    db.session.add(user)
    db.session.commit()
    return user


def auth(user):
    return {"Authorization": "Bearer " + create_access_token(identity=str(user.id))}


def remove_file_safe(path, retries=10, delay=0.2):
    for _ in range(retries):
        try:
            if os.path.exists(path):
                os.remove(path)
            return
        except PermissionError:
            time.sleep(delay)


def main():
    suffix = uuid.uuid4().hex[:8]
    client = app.test_client()
    redis_client = app.extensions["redis_client"]
    users = []
    report_ids = []

    try:
        with app.app_context():
            admin = make_user(f"admin-{suffix}@example.invalid", "admin")
            fisher = make_user(f"riba-{suffix}@example.invalid", "fisherman")
            users = [admin, fisher]
            admin_h, fisher_h = auth(admin), auth(fisher)

        check("ribolovac ne trazi izvestaj", client.post("/admin/reports", headers=fisher_h).status_code, 403)
        check("bez tokena", client.post("/admin/reports").status_code, 401)

        r = client.post("/admin/reports", headers=admin_h)
        check("admin trazi izvestaj", r.status_code, 202)
        report_id = r.get_json()["report_id"]
        report_ids.append(report_id)

        check("ribolovac ne cita status", client.get(f"/admin/reports/{report_id}", headers=fisher_h).status_code, 403)

        # Ako pdf_worker nije pokrenut, obradimo zadatak sami. Ako jeste, on ga je
        # verovatno vec uzeo, pa ce ovo samo sacekati prazan red.
        pdf_worker.process_next(redis_client, wait_seconds=1)

        status = None
        for _ in range(20):
            status = client.get(f"/admin/reports/{report_id}", headers=admin_h).get_json()["status"]
            if status in ("done", "failed"):
                break
            time.sleep(0.5)
        check("status izvestaja", status, "done")

        d = client.get(f"/admin/reports/{report_id}/download", headers=admin_h)
        check("preuzimanje", d.status_code, 200)
        check("tip fajla", d.mimetype, "application/pdf")
        check("pocinje sa %PDF", d.data[:5], b"%PDF-")

        check("nepostojeci izvestaj", client.get(f"/admin/reports/{uuid.uuid4().hex}", headers=admin_h).status_code, 404)
        check("neispravan id", client.get("/admin/reports/abc/download", headers=admin_h).status_code, 404)
    finally:
        with app.app_context():
            for user in users:
                db.session.delete(db.session.get(User, user.id))
            db.session.commit()
        for rid in report_ids:
            redis_client.delete(status_key(rid))
            remove_file_safe(report_path(rid))

    print()
    print("SVE PROSLO" if not failures else f"PALO: {failures}")


if __name__ == "__main__":
    main()