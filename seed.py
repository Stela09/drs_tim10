"""Podaci za lokalnu demonstraciju. Posle migracija pokreni python seed.py iz korena projekta."""

import secrets
from collections import Counter
from datetime import date, timedelta

from app import app
from auth.password_utils import hash_password
from locations.cache import invalidate_location_caches
from locations.validation import validate_location
from catches.validation import validate_catch
from models import Catch, Comment, Favorite, Location, Rating, User, db


AUTHORS = ["Petar", "Jovan", "Luka", "Stefan", "Nikola", "Milan"]
ANGLERS = ["Marko", "Ivan", "Filip", "Dušan", "Pavle", "Nemanja", "Vuk", "Uroš", "Igor", "Dejan"]


def address(prefix, number):
    # Prva tri naloga zadržavaju adrese iz KT1.
    suffix = str(number) if number > 1 else ""
    return f"{prefix}{suffix}@example.invalid"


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


# Broj autora, tip iz prethodna tri primera, naziv, koordinate i ciljne vrste.
# Koordinate i svi rezultati ribolova su ilustrativni.
EXTRA = [
    (2, "lake", "Borkovačko jezero", 45.034, 19.812, ["Šaran", "Amur"]),
    (2, "river", "Tisa - Bečej", 45.618, 20.060, ["Som", "Smuđ"]),
    (2, "lake", "Zobnatičko jezero", 45.855, 19.640, ["Šaran", "Babuška"]),
    (3, "river", "Dunav - Apatin", 45.672, 18.963, ["Smuđ", "Som"]),
    (3, "lake", "Srebrno jezero", 44.762, 21.476, ["Šaran", "Amur"]),
    (3, "canal", "Kanal DTD - Vrbas", 45.574, 19.641, ["Štuka", "Grgeč"]),
    (4, "lake", "Bovansko jezero", 43.633, 21.717, ["Šaran", "Babuška"]),
    (4, "river", "Sava - Šabac", 44.764, 19.703, ["Som", "Smuđ"]),
    (5, "river", "Dunav - Zemun", 44.846, 20.418, ["Smuđ", "Som"]),
    (5, "lake", "Gružansko jezero", 43.932, 20.700, ["Šaran", "Amur"]),
    (6, "lake", "Ledinačko jezero", 45.169, 19.789, ["Šaran", "Babuška"]),
    (6, "lake", "Jezero Čelarevo", 45.277, 19.523, ["Šaran", "Amur"]),
]

# Ocene četiri različita posetioca po lokaciji, grupisane po autoru.
RATINGS = [(5, 5, 4, 5), (5, 4, 4, 5), (4, 5, 4, 4),
           (4, 3, 5, 4), (3, 4, 4, 3), (2, 3, 4, 3)]
COMMENTS = {
    "river": ("Tok reke", "U sumrak je bilo više aktivnosti uz ivicu glavnog toka."),
    "lake": ("Jutro na jezeru", "Najviše ugriza bilo je rano ujutru, blizu obale."),
    "canal": ("Pored trske", "Sporije povlačenje varalice dalo je najbolji rezultat."),
}
# Osnovna masa u kilogramima i dužina u centimetrima.
MEASURES = {"Šaran": (3.2, 54), "Amur": (4.1, 70), "Babuška": (0.4, 24),
            "Smuđ": (2.2, 60), "Som": (7.5, 97), "Štuka": (2.8, 73), "Grgeč": (0.5, 29)}


def places():
    templates = {data["water_type"]: data for data in LOCATIONS}
    for data in LOCATIONS:
        yield 1, data
    for author, water, name, lat, lon, fish in EXTRA:
        yield author, dict(templates[water], name=name, latitude=lat, longitude=lon, target_fish=fish)


def account(name, email, role, credentials):
    user = db.session.scalar(db.select(User).filter_by(email=email))
    if user is not None:
        if user.role != role and not (role == "fisherman" and user.role == "author"):
            raise ValueError(f"{email} ima drugu ulogu. Upis je otkazan.")
        return user
    password = secrets.token_hex(12)
    user = User(first_name=name, last_name="Demo", email=email, role=role,
                password_hash=hash_password(password), date_of_birth=date(2000, 1, 1),
                gender="Muški", country="Srbija", street="Testna", house_number="1")
    db.session.add(user)
    credentials.append((email, password))
    return user


def ensure(model, counts, key, **fields):
    row = db.session.scalar(db.select(model).filter_by(**key))
    if row is None:
        row = model(**key, **fields)
        db.session.add(row)
        counts[model] += 1
    return row


def populate():
    credentials = []
    counts = Counter()
    account("Admin", address("admin", 1), "admin", credentials)
    authors = [account(name, address("autor", n), "author", credentials)
               for n, name in enumerate(AUTHORS, 1)]
    anglers = [account(name, address("ribolovac", n), "fisherman", credentials)
               for n, name in enumerate(ANGLERS, 1)]
    db.session.flush()
    counts[User] = len(credentials)

    for i, (number, data) in enumerate(places()):
        fields, error = validate_location(data)
        if error:
            raise ValueError(error)
        key = dict(author_id=authors[number - 1].id, name=fields.pop("name"))
        location = ensure(Location, counts, key, **fields)
        db.session.flush()
        for j, value in enumerate(RATINGS[number - 1]):
            visitor = anglers[(i + j) % len(anglers)]
            pair = dict(user_id=visitor.id, location_id=location.id)
            ensure(Rating, counts, pair, value=value)
            if j <= i % 4:
                ensure(Favorite, counts, pair)
            if j == 0:
                title, text = COMMENTS[data["water_type"]]
                ensure(Comment, counts, dict(pair, title=title), text=text)

        for j, species in enumerate(data["target_fish"]):
            visitor = anglers[(i + j) % len(anglers)]
            kg, cm = MEASURES[species]
            # Fiksni datumi sprečavaju dupliranje pri pokretanju drugog dana.
            day = date(2025, 5, 1) + timedelta(days=7 * i + j)
            catch, error = validate_catch(dict(species=species, caught_on=day.isoformat(),
                                               weight_kg=round(kg + i * 0.03, 2), length_cm=cm + i % 6))
            if error:
                raise ValueError(error)
            catch_key = dict(user_id=visitor.id, location_id=location.id,
                             caught_on=catch.pop("caught_on"), species=catch.pop("species"))
            ensure(Catch, counts, catch_key, **catch)
    db.session.flush()
    return counts, credentials


def seed():
    with db.session.begin():
        counts, credentials = populate()
    if any(counts.values()):
        invalidate_location_caches()
    print(f"Novih naloga: {counts[User]}, novih lokacija: {counts[Location]}.")
    print(f"Novih ocena: {counts[Rating]}, omiljenih: {counts[Favorite]}, "
          f"komentara: {counts[Comment]}, ulova: {counts[Catch]}.")
    if credentials:
        print("Sačuvaj lozinke privatno. Prikazuju se samo pri kreiranju naloga.")
        for email, password in credentials:
            print(email, password)


if __name__ == "__main__":
    with app.app_context():
        seed()
