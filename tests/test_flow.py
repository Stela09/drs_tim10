"""
Test celog auth toka preko Flask test klijenta (bez Postman-a).

Pokretanje (iz foldera projekta, sa pokrenutim docker compose):
    .\\.venv\\Scripts\\python.exe -B test_flow.py

Skripta sama pravi test korisnike (admin i ribolovac), proverava rute
i na kraju briše sve što je napravila (korisnike i Redis ključeve).
"""
import uuid

from flask_jwt_extended import decode_token

from app import app
from models import User, db

PASSWORD = "Test1234!"
failures = []


def check(name, got, expected):
    ok = got == expected
    if not ok:
        failures.append(name)
    print(f"[{'OK    ' if ok else 'GRESKA'}] {name}: {got!r} (ocekivano {expected!r})")


def auth(token):
    return {"Authorization": "Bearer " + token}


def payload(email):
    return {
        "first_name": "Test",
        "last_name": "Korisnik",
        "email": email,
        "password": PASSWORD,
        "date_of_birth": "1990-01-01",
        "gender": "test",
        "country": "Serbia",
        "street": "Testna",
        "house_number": "1",
    }


def main():
    suffix = uuid.uuid4().hex[:8]
    admin_email = f"admin-{suffix}@example.invalid"
    user_email = f"riba-{suffix}@example.invalid"
    victim_email = f"brisanje-{suffix}@example.invalid"

    client = app.test_client()
    redis_client = app.extensions["redis_client"]
    jtis = []

    def login(email, password=PASSWORD):
        r = client.post("/auth/login", json={"email": email, "password": password})
        if r.status_code == 200:
            token = r.get_json()["access_token"]
            jtis.append(decode_token(token)["jti"])
            return r, token
        return r, None

    try:
        # --- Registracija ---
        check("register ribolovac", client.post("/auth/register", json=payload(user_email)).status_code, 201)
        check("register admin", client.post("/auth/register", json=payload(admin_email)).status_code, 201)
        check("register duplikat", client.post("/auth/register", json=payload(user_email)).status_code, 409)
        check("register predugacko polje", client.post("/auth/register", json={**payload(f"dugo-{suffix}@example.invalid"), "house_number": "x" * 31}).status_code, 400)

        preflight = client.options("/auth/login", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
        check("CORS dozvoljen klijent", preflight.headers.get("Access-Control-Allow-Origin"), "http://localhost:5173")
        tudj = client.options("/auth/login", headers={"Origin": "http://tudji-sajt.com", "Access-Control-Request-Method": "POST"})
        check("CORS tudji sajt", tudj.headers.get("Access-Control-Allow-Origin"), None)

        # Admina pravimo direktno u bazi (svi novi nalozi su ribolovci)
        admin = db.session.scalars(db.select(User).filter_by(email=admin_email)).first()
        admin.role = "admin"
        db.session.commit()

        # --- Login ---
        r, user_token = login(user_email)
        check("login ribolovac", r.status_code, 200)
        r, admin_token = login(admin_email)
        check("login admin", r.status_code, 200)

        # --- Profil ---
        r = client.get("/auth/me", headers=auth(user_token))
        check("GET /me", r.status_code, 200)
        check("GET /me uloga", r.get_json()["role"], "fisherman")

        check("PATCH /me ulica", client.patch("/auth/me", json={"street": "Nova ulica"}, headers=auth(user_token)).status_code, 200)
        check("GET /me ulica sacuvana", client.get("/auth/me", headers=auth(user_token)).get_json()["street"], "Nova ulica")
        check("PATCH /me uloga zabranjena", client.patch("/auth/me", json={"role": "admin"}, headers=auth(user_token)).status_code, 400)
        check("PATCH /me nepoznato polje", client.patch("/auth/me", json={"city": "x"}, headers=auth(user_token)).status_code, 400)

        # --- Promena lozinke ---
        NEW_PASSWORD = "NovaLozinka123"

        def change_password(current, new, token=user_token):
            return client.patch("/auth/me/password", json={"current_password": current, "new_password": new}, headers=auth(token)).status_code

        check("lozinka: bez tokena", client.patch("/auth/me/password", json={}).status_code, 401)
        check("lozinka: pogresna trenutna", change_password("pogresna123", NEW_PASSWORD), 400)
        check("lozinka: prekratka nova", change_password(PASSWORD, "kratka"), 400)
        check("lozinka: ista kao stara", change_password(PASSWORD, PASSWORD), 400)
        check("lozinka: promena", change_password(PASSWORD, NEW_PASSWORD), 200)
        check("login sa novom lozinkom", client.post("/auth/login", json={"email": user_email, "password": NEW_PASSWORD}).status_code, 200)
        check("lozinka: vracanje na staru", change_password(NEW_PASSWORD, PASSWORD), 200)

        # --- Zahtev za autora ---
        check("zahtev za autora", client.post("/auth/author-request", headers=auth(user_token)).status_code, 201)
        check("zahtev duplikat", client.post("/auth/author-request", headers=auth(user_token)).status_code, 409)

        check("ribolovac ne vidi admin listu", client.get("/auth/admin/author-requests", headers=auth(user_token)).status_code, 403)
        r = client.get("/auth/admin/author-requests", headers=auth(admin_token))
        check("admin lista", r.status_code, 200)
        mine = [x for x in r.get_json() if x["email"] == user_email]
        check("zahtev je u listi", len(mine), 1)
        request_id = mine[0]["request_id"]

        # --- Odbijanje ---
        url = f"/auth/admin/author-requests/{request_id}/decision"
        check("odbijanje bez razloga", client.post(url, json={"decision": "rejected"}, headers=auth(admin_token)).status_code, 400)
        check("odbijanje sa razlogom", client.post(url, json={"decision": "rejected", "reason": "Nedovoljno iskustva"}, headers=auth(admin_token)).status_code, 200)
        check("ponovna odluka", client.post(url, json={"decision": "approved"}, headers=auth(admin_token)).status_code, 409)
        check("uloga posle odbijanja", client.get("/auth/me", headers=auth(user_token)).get_json()["role"], "fisherman")

        # --- Novi zahtev posle odbijanja, pa odobravanje ---
        check("novi zahtev posle odbijanja", client.post("/auth/author-request", headers=auth(user_token)).status_code, 201)
        r = client.get("/auth/admin/author-requests", headers=auth(admin_token))
        new_id = [x for x in r.get_json() if x["email"] == user_email][0]["request_id"]
        url = f"/auth/admin/author-requests/{new_id}/decision"
        check("odobravanje", client.post(url, json={"decision": "approved"}, headers=auth(admin_token)).status_code, 200)
        check("uloga posle odobravanja", client.get("/auth/me", headers=auth(user_token)).get_json()["role"], "author")

        # --- Admin: korisnici, brojevi, brisanje ---
        admin_id = client.get("/auth/me", headers=auth(admin_token)).get_json()["id"]
        check("ribolovac ne vidi listu korisnika", client.get("/admin/users", headers=auth(user_token)).status_code, 403)
        r = client.get("/admin/users", headers=auth(admin_token))
        check("admin lista korisnika", r.status_code, 200)
        check("lista nema hes lozinke", any("password_hash" in u for u in r.get_json()), False)
        check("test korisnik je u listi", user_email in [u["email"] for u in r.get_json()], True)

        r = client.get("/admin/stats", headers=auth(admin_token))
        check("admin brojevi", r.status_code, 200)
        stats = r.get_json()
        check("brojevi: autori + ribolovci = ukupno", stats["authors"] + stats["fishermen"], stats["total_users"])

        
        client.post("/auth/register", json=payload(victim_email))
        victim_id = [u["id"] for u in client.get("/admin/users", headers=auth(admin_token)).get_json() if u["email"] == victim_email][0]
        check("ne-admin ne brise naloge", client.delete(f"/admin/users/{victim_id}", headers=auth(user_token)).status_code, 403)
        check("admin ne brise admina", client.delete(f"/admin/users/{admin_id}", headers=auth(admin_token)).status_code, 403)
        check("brisanje nepostojeceg", client.delete("/admin/users/99999999", headers=auth(admin_token)).status_code, 404)
        check("brisanje naloga", client.delete(f"/admin/users/{victim_id}", headers=auth(admin_token)).status_code, 200)
        r = client.get("/admin/users", headers=auth(admin_token))
        check("obrisan nije u listi", victim_email in [u["email"] for u in r.get_json()], False)

        # --- Odjava (blacklist) ---
        check("logout", client.post("/auth/logout", headers=auth(user_token)).status_code, 200)
        check("token posle logout-a", client.get("/auth/me", headers=auth(user_token)).status_code, 401)

        # --- Blokada posle 3 neuspesna pokusaja ---
        results = [client.post("/auth/login", json={"email": user_email, "password": "pogresna"}).status_code for _ in range(3)]
        check("3 pogresna pokusaja", results, [401, 401, 429])
        check("tacna lozinka dok je blokiran", client.post("/auth/login", json={"email": user_email, "password": PASSWORD}).status_code, 429)

    finally:
        # --- Ciscenje ---
        for email in (admin_email, user_email, victim_email):
            redis_client.delete(f"auth:login-failures:{email}", f"auth:login-lock:{email}")
            user = db.session.scalars(db.select(User).filter_by(email=email)).first()
            if user:
                db.session.delete(user)
        db.session.commit()
        for jti in jtis:
            redis_client.delete(f"jwt:revoked:{jti}")
        print("Test podaci obrisani.")

    print()
    if failures:
        print(f"{len(failures)} provera nije prošlo:")
        for name in failures:
            print(" -", name)
    else:
        print("Sve provere su prošle.")


if __name__ == "__main__":
    with app.app_context():
        main()