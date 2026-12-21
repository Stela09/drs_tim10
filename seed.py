"""Lokalni KT1 demo. Posle migracija pokreni python seed.py iz korena projekta."""

import secrets
from datetime import date

from app import app
from auth.password_utils import hash_password
from locations.cache import invalidate_location_caches
from locations.validation import validate_location
from models import Location, User, db


ACCOUNTS = [
    ("Admin", "admin@example.invalid", "admin"),
    ("Petar", "autor@example.invalid", "author"),
    ("Marko", "ribolovac@example.invalid", "fisherman"),
]

# Primeri za demonstraciju, sa okvirnim koordinatama.
LOCATIONS = [
    dict(
        name="Dunav - Novi Sad", latitude=45.242, longitude=19.855,
        water_type="river", target_fish=["Smuđ", "Som"],
        season="Jesen", time_of_day="Sumrak", recommended_duration_hours=4,
        difficulty="advanced", recommended_anglers=2, equipment="Štap i silikonci",
        technique="Voditi varalicu uz dno.", tags=["permit_required"],
    ),
    dict(
        name="Palićko jezero", latitude=46.09, longitude=19.75,
        water_type="lake", target_fish=["Šaran", "Babuška"],
        season="Proleće", time_of_day="Jutro", recommended_duration_hours=3,
        difficulty="beginner", recommended_anglers=3, equipment="Plovak i kukuruz",
        technique="Podesiti dubinu plovka i zabaciti sa obale.", tags=["kid_friendly"],
    ),
    dict(
        name="Kanal DTD - Rumenka", latitude=45.30, longitude=19.75,
        water_type="canal", target_fish=["Štuka", "Grgeč"],
        season="Jesen", time_of_day="Popodne", recommended_duration_hours=2,
        difficulty="intermediate", recommended_anglers=1, equipment="Štap i varalice",
        technique="Ravnomerno povlačiti varalicu uz trsku.", tags=["permit_required"],
    ),
]


def seed():
    credentials = []
    added = 0
    with db.session.begin():
        for name, email, role in ACCOUNTS:
            user = db.session.scalar(db.select(User).filter_by(email=email))
            if user is None:
                password = secrets.token_hex(12)
                user = User(
                    first_name=name, last_name="Demo", email=email, role=role,
                    password_hash=hash_password(password), date_of_birth=date(2000, 1, 1),
                    gender="Muški", country="Srbija", street="Testna", house_number="1",
                )
                db.session.add(user)
                credentials.append((email, password))
            elif role == "fisherman" and user.role == "author":
                print(f"{email} je već unapređen u autora. Uloga ostaje ista.")
            elif user.role != role:
                raise SystemExit(f"{email} ima drugu ulogu. Upis je otkazan.")
            if role == "author":
                author = user

        db.session.flush()
        for data in LOCATIONS:
            fields, error = validate_location(data)
            if error:
                raise ValueError(error)
            existing = db.session.scalar(db.select(Location.id).filter_by(
                author_id=author.id, name=fields["name"]
            ))
            if existing is None:
                db.session.add(Location(author_id=author.id, **fields))
                added += 1

    if added:
        invalidate_location_caches()
    print(f"Novih naloga: {len(credentials)}, novih lokacija: {added}.")
    if credentials:
        print("Sačuvaj lozinke privatno. Prikazuju se samo pri kreiranju naloga.")
        for email, password in credentials:
            print(email, password)


if __name__ == "__main__":
    with app.app_context():
        seed()
