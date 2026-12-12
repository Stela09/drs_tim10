"""
Test admin WebSocket-a (namespace /admin) preko Socket.IO test klijenta.

Pokretanje (iz foldera projekta, sa pokrenutim docker compose):
    .\\.venv\\Scripts\\python.exe -B test_socket.py

Proverava: ko sme da se poveze (samo admin sa ispravnim tokenom), i da admin
dobija dogadjaj "author_request_created" cim ribolovac posalje zahtev za autora.
Na kraju brise sve sto je napravila.
"""
import uuid
from datetime import date

from flask_jwt_extended import create_access_token

from app import app
from extensions import socketio
from models import User, db

NAMESPACE = "/admin"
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


def token_for(user):
    return create_access_token(identity=str(user.id))


def connect(token):
    auth = {"access_token": token} if token else None
    return socketio.test_client(app, namespace=NAMESPACE, auth=auth)


def main():
    suffix = uuid.uuid4().hex[:8]
    http = app.test_client()
    users = []
    sockets = []

    try:
        with app.app_context():
            admin = make_user(f"admin-{suffix}@example.invalid", "admin")
            fisher = make_user(f"riba-{suffix}@example.invalid", "fisherman")
            users = [admin, fisher]
            admin_token = token_for(admin)
            revoked_token = token_for(admin)
            fisher_token = token_for(fisher)

        # --- Ko sme da se poveze ---
        no_token = connect(None)
        check("bez tokena: odbijen", no_token.is_connected(NAMESPACE), False)

        bad_token = connect("ovo-nije-token")
        check("los token: odbijen", bad_token.is_connected(NAMESPACE), False)

        fisher_sock = connect(fisher_token)
        check("ribolovac: odbijen", fisher_sock.is_connected(NAMESPACE), False)

        http.post("/auth/logout", headers={"Authorization": "Bearer " + revoked_token})
        revoked_sock = connect(revoked_token)
        check("odjavljen token: odbijen", revoked_sock.is_connected(NAMESPACE), False)

        admin_sock = connect(admin_token)
        sockets.append(admin_sock)
        check("admin: povezan", admin_sock.is_connected(NAMESPACE), True)
        admin_sock.get_received(NAMESPACE)  # ocisti poruke od povezivanja

        # --- Dogadjaj u realnom vremenu ---
        r = http.post("/auth/author-request", headers={"Authorization": "Bearer " + fisher_token})
        check("ribolovac salje zahtev", r.status_code, 201)

        events = admin_sock.get_received(NAMESPACE)
        check("admin dobio 1 dogadjaj", len(events), 1)
        if events:
            check("naziv dogadjaja", events[0]["name"], "author_request_created")
            payload = events[0]["args"][0]
            check("dogadjaj sadrzi email ribolovca", payload["email"], f"riba-{suffix}@example.invalid")
            check("dogadjaj sadrzi request_id", isinstance(payload["request_id"], int), True)

    finally:
        for sock in sockets:
            if sock.is_connected(NAMESPACE):
                sock.disconnect(NAMESPACE)
        with app.app_context():
            for user in users:
                obj = db.session.get(User, user.id)
                if obj is not None:
                    db.session.delete(obj)
            db.session.commit()

    print()
    print("SVE PROSLO" if not failures else f"PALO: {failures}")


if __name__ == "__main__":
    main()