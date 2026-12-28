"""
Test dnevnika ulova (catches) preko Flask test klijenta.

Pokretanje (iz korena projekta, sa pokrenutim docker compose):
    python -B -m tests.test_catches

Skripta sama pravi korisnike i lokaciju, a na kraju brise sve sto je napravila.
Proverava: kreiranje i validaciju, listu, rekordni ulov, da samo vlasnik menja
i brise, obavestenje pratiocu (WebSocket) i brisanje lokacije sa ulovima.
"""
import uuid
from datetime import date, timedelta

from flask_jwt_extended import create_access_token

from app import app
from extensions import socketio
from locations.followers import NOTIFICATIONS_NAMESPACE
from models import Catch, Follow, Location, User, db

failures = []


def check(name, got, expected):
    ok = got == expected
    if not ok:
        failures.append(name)
    print(f"[{'OK    ' if ok else 'GRESKA'}] {name}: {got!r} (ocekivano {expected!r})")


def make_user(email, role="fisherman"):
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


def main():
    suffix = uuid.uuid4().hex[:8]
    client = app.test_client()
    user_ids = []
    location_id = None

    try:
        with app.app_context():
            author = make_user(f"ulov-autor-{suffix}@example.invalid", "author")
            angler = make_user(f"ulov-ribolovac-{suffix}@example.invalid")
            other = make_user(f"ulov-drugi-{suffix}@example.invalid")
            user_ids = [author.id, angler.id, other.id]

            location = Location(
                author_id=author.id, name="Test lokacija", latitude=45.0, longitude=20.0,
                water_type="river", target_fish=["saran"], season="leto", time_of_day="zora",
                recommended_duration_hours=3, difficulty="beginner", recommended_anglers=2,
                equipment="stap", technique="plovak", tags=[],
            )
            db.session.add(location)
            db.session.commit()
            location_id = location.id

            # Autor prati lokaciju, pa treba da dobije obavestenje o novom ulovu.
            db.session.add(Follow(user_id=author.id, location_id=location_id))
            db.session.commit()

            h_author, h_angler, h_other = auth(author), auth(angler), auth(other)
            author_id = author.id

        base = f"/locations/{location_id}/catches"
        today = date.today().isoformat()
        good = {"species": "Šaran", "weight_kg": 4.5, "length_cm": 60, "caught_on": today}

        # --- Obavestenje pratiocu preko WebSocket-a ---
        with app.app_context():
            token = h_author["Authorization"].split(" ", 1)[1]
        ws = socketio.test_client(
            app, namespace=NOTIFICATIONS_NAMESPACE, auth={"access_token": token}
        )
        check("ws povezan", ws.is_connected(NOTIFICATIONS_NAMESPACE), True)

        # --- Validacija ---
        check("bez tokena", client.post(base, json=good).status_code, 401)
        check("nepoznata lokacija", client.post("/locations/999999999/catches", json=good, headers=h_angler).status_code, 404)
        check("tezina 0", client.post(base, json={**good, "weight_kg": 0}, headers=h_angler).status_code, 400)
        check("tezina tekst", client.post(base, json={**good, "weight_kg": "mnogo"}, headers=h_angler).status_code, 400)
        check("bez vrste", client.post(base, json={k: v for k, v in good.items() if k != "species"}, headers=h_angler).status_code, 400)
        check("losa vrsta", client.post(base, json={**good, "species": "  "}, headers=h_angler).status_code, 400)
        check("losa duzina", client.post(base, json={**good, "length_cm": -5}, headers=h_angler).status_code, 400)
        check("losa dat.", client.post(base, json={**good, "caught_on": "danas"}, headers=h_angler).status_code, 400)
        future = (date.today() + timedelta(days=1)).isoformat()
        check("buduci datum", client.post(base, json={**good, "caught_on": future}, headers=h_angler).status_code, 400)

        # --- Kreiranje ---
        r = client.post(base, json=good, headers=h_angler)
        check("kreiranje", r.status_code, 201)
        small_id = r.get_json()["id"]
        check("kreiranje: vrsta", r.get_json()["species"], "Šaran")

        received = ws.get_received(NOTIFICATIONS_NAMESPACE)
        check("pratilac dobio obavestenje", [e["name"] for e in received], ["new_catch"])
        check("obavestenje: vrsta", received[0]["args"][0]["species"], "Šaran")

        r = client.post(base, json={**good, "species": "Smuđ", "weight_kg": 7.2, "length_cm": 75}, headers=h_other)
        check("drugi ulov", r.status_code, 201)
        big_id = r.get_json()["id"]

        # Autor svoj ulov ne dobija kao obavestenje.
        ws.get_received(NOTIFICATIONS_NAMESPACE)
        client.post(base, json=good, headers=h_author)
        check("autor ne dobija svoje", ws.get_received(NOTIFICATIONS_NAMESPACE), [])
        ws.disconnect(NOTIFICATIONS_NAMESPACE)

        # --- Lista i rekord ---
        r = client.get(base, headers=h_other)
        check("lista", r.status_code, 200)
        check("lista: total", r.get_json()["total"], 3)
        check("lista: paginacija", client.get(base + "?per_page=2", headers=h_other).get_json()["items"].__len__(), 2)
        check("lista: losa strana", client.get(base + "?page=0", headers=h_other).status_code, 400)

        r = client.get(base + "/record", headers=h_other)
        check("rekord: id", r.get_json()["record"]["id"], big_id)
        check("rekord: tezina", r.get_json()["record"]["weight_kg"], 7.2)

        # --- Moji zapisi, izmena i brisanje (samo vlasnik) ---
        mine = client.get("/catches/mine", headers=h_angler).get_json()["items"]
        check("moji: broj", len(mine), 1)
        check("moji: ime lokacije", mine[0]["location_name"], "Test lokacija")
        check("tudj zapis GET", client.get(f"/catches/{small_id}", headers=h_other).status_code, 403)
        check("tudj zapis PATCH", client.patch(f"/catches/{small_id}", json={"weight_kg": 99}, headers=h_other).status_code, 403)
        check("tudj zapis DELETE", client.delete(f"/catches/{small_id}", headers=h_other).status_code, 403)
        check("zapis ne postoji", client.get("/catches/999999999", headers=h_angler).status_code, 404)

        r = client.patch(f"/catches/{small_id}", json={"weight_kg": 10}, headers=h_angler)
        check("izmena", r.status_code, 200)
        check("izmena: tezina", r.get_json()["weight_kg"], 10.0)
        check("izmena: prazno", client.patch(f"/catches/{small_id}", json={}, headers=h_angler).status_code, 400)
        check("novi rekord", client.get(base + "/record", headers=h_other).get_json()["record"]["id"], small_id)

        check("brisanje", client.delete(f"/catches/{small_id}", headers=h_angler).status_code, 200)
        check("posle brisanja", client.get(f"/catches/{small_id}", headers=h_angler).status_code, 404)
        check("rekord posle brisanja", client.get(base + "/record", headers=h_other).get_json()["record"]["id"], big_id)

        # --- Brisanje lokacije brise i ulove (ON DELETE CASCADE) ---
        check("brisanje lokacije", client.delete(f"/locations/{location_id}", headers=h_author).status_code, 200)
        with app.app_context():
            left = db.session.scalar(db.select(db.func.count(Catch.id)).where(Catch.location_id == location_id))
        check("ulovi obrisani sa lokacijom", left, 0)
        location_id = None
    finally:
        with app.app_context():
            if location_id is not None:
                db.session.execute(db.delete(Location).where(Location.id == location_id))
            if user_ids:
                db.session.execute(db.delete(User).where(User.id.in_(user_ids)))
            db.session.commit()

    print()
    if failures:
        print(f"Palo je {len(failures)} provera: {failures}")
        raise SystemExit(1)
    print("Sve provere su prosle.")


if __name__ == "__main__":
    main()
