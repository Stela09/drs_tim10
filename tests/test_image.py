"""
Test slike profila (POST /auth/me/image) preko Flask test klijenta.

Pokretanje (iz foldera projekta, sa pokrenutim docker compose):
    .\\.venv\\Scripts\\python.exe -B -m tests.test_image

Skripta sama pravi korisnika i slike u memoriji, a na kraju brise sve sto je
napravila (korisnika i sacuvane slike).
"""
import os
import uuid
from datetime import date
from io import BytesIO

from flask_jwt_extended import create_access_token
from PIL import Image

from app import app
from auth.image_utils import MAX_IMAGE_BYTES, delete_local_image
from models import UploadedImage, User, db

failures = []


def check(name, got, expected):
    ok = got == expected
    if not ok:
        failures.append(name)
    print(f"[{'OK    ' if ok else 'GRESKA'}] {name}: {got!r} (ocekivano {expected!r})")


def make_image(fmt, size=(40, 40)):
    buffer = BytesIO()
    Image.new("RGB", size, (30, 90, 160)).save(buffer, format=fmt)
    buffer.seek(0)
    return buffer


def main():
    suffix = uuid.uuid4().hex[:8]
    client = app.test_client()
    user_id = None
    urls = []

    try:
        with app.app_context():
            user = User(
                first_name="Test", last_name="Korisnik", email=f"slika-{suffix}@example.invalid",
                password_hash="nije-za-login", date_of_birth=date(1990, 1, 1), gender="test",
                country="Serbia", street="Testna", house_number="1", role="fisherman",
            )
            db.session.add(user)
            db.session.commit()
            user_id = user.id
            headers = {"Authorization": "Bearer " + create_access_token(identity=str(user.id))}

        def upload(file_obj, name, token=headers):
            return client.post(
                "/auth/me/image", data={"image": (file_obj, name)},
                content_type="multipart/form-data", headers=token,
            )

        check("bez tokena", client.post("/auth/me/image").status_code, 401)
        check("bez fajla", client.post("/auth/me/image", headers=headers).status_code, 400)
        check("tekst umesto slike", upload(BytesIO(b"ovo nije slika"), "lazna.png").status_code, 400)
        check("prazan fajl", upload(BytesIO(b""), "prazna.png").status_code, 400)
        check("nedozvoljen format (GIF)", upload(make_image("GIF"), "a.gif").status_code, 400)
        check("prevelika slika", upload(BytesIO(b"x" * (MAX_IMAGE_BYTES + 10)), "velika.png").status_code, 413)

        png = make_image("PNG").getvalue()
        r = upload(BytesIO(png), "profil.png")
        check("PNG: upload", r.status_code, 200)
        url1 = r.get_json()["profile_image_url"]
        urls.append(url1)
        check("PNG: url pocinje sa /uploads/", url1.startswith("/uploads/"), True)

        me = client.get("/auth/me", headers=headers).get_json()
        check("GET /me ima url slike", me["profile_image_url"], url1)

        served = client.get(url1)
        check("slika se servira", served.status_code, 200)
        check("tip slike", served.mimetype, "image/png")
        with app.app_context():
            row = db.session.get(UploadedImage, url1)
            check("PNG je u bazi", row is not None and row.data == png, True)
        check("isti sadržaj preko HTTP", served.data == png, True)
        served.close()

        r = upload(make_image("JPEG"), "nova.jpg")
        check("JPEG: zamena slike", r.status_code, 200)
        url2 = r.get_json()["profile_image_url"]
        urls.append(url2)
        check("nova slika ima drugi url", url2 != url1, True)
        check("stara slika je obrisana", client.get(url1).status_code, 404)

        with app.app_context():
            check("stari zapis obrisan", db.session.get(UploadedImage, url1) is None, True)
        check("path traversal", client.get("/uploads/..%2Fapp.py").status_code, 404)
    finally:
        with app.app_context():
            if user_id is not None:
                obj = db.session.get(User, user_id)
                if obj is not None:
                    db.session.delete(obj)
                    db.session.commit()
            for url in urls:
                check("nema zaostale slike", db.session.get(UploadedImage, url) is None, True)
                delete_local_image(url)

    print()
    print("SVE PROSLO" if not failures else f"PALO: {failures}")


if __name__ == "__main__":
    main()