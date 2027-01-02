"""
Podaci za PDF izveštaj (pravi upiti nad bazom).

Izveštaj sadrži:
  - top 5 autora po prosečnoj oceni,
  - najčešće ulovljenu vrstu ribe,
  - ukupan broj zabeleženih ulova.

Rangiranje autora je isto kao na stranici "Top autori" (locations/authors.py):
prosečna ocena je prosek SVIH ocena na lokacijama autora, računaju se samo
autori sa bar jednom ocenom, a kod iste ocene je bolji onaj sa više ocena.
"Broj lokacija" je ukupan broj lokacija koje je autor objavio.

Vrste riba se porede bez obzira na velika i mala slova i razmake ("Šaran" i
"šaran " su ista vrsta); spajanje radi Python, ne baza.

Worker nema Flask zahtev, pa upite izvršava u app kontekstu.

Oblik rečnika (isti kao ranije, samo "is_demo" je False):
    {
        "is_demo": False,
        "top_authors": [{"name": str, "avg_rating": float, "locations": int}, ...],  # do 5
        "most_caught_fish": {"species": str, "count": int},
        "total_catches": int,
    }
"""

TOP_AUTHORS_LIMIT = 5


def collect_report_data():
    # Uvoz je unutar funkcije da se Flask app ne pravi pri samom uvozu fajla.
    from app import app
    from models import Catch, Location, Rating, User, db

    with app.app_context():
        locations_count = (
            db.select(db.func.count(Location.id))
            .where(Location.author_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )

        author_rows = db.session.execute(
            db.select(
                User.first_name,
                User.last_name,
                db.func.avg(Rating.value),
                locations_count,
            )
            .join(Location, Location.author_id == User.id)
            .join(Rating, Rating.location_id == Location.id)
            .group_by(User.id)
            .order_by(
                db.func.avg(Rating.value).desc(),
                db.func.count(Rating.id).desc(),
                User.id,
            )
            .limit(TOP_AUTHORS_LIMIT)
        ).all()

        top_authors = [
            {
                "name": f"{first_name} {last_name}",
                "avg_rating": round(float(average), 2),
                "locations": int(locations),
            }
            for first_name, last_name, average, locations in author_rows
        ]

        total_catches = db.session.scalar(db.select(db.func.count(Catch.id))) or 0

        species_rows = db.session.execute(
            db.select(Catch.species, db.func.count(Catch.id)).group_by(Catch.species)
        ).all()

    # Vrste se spajaju u Pythonu (a ne u SQL-u), da poređenje ne zavisi od
    # jezičkih podešavanja baze: "Šaran" i "šaran " su ista vrsta.
    species_counts = {}
    for species, count in species_rows:
        key = species.strip().lower()
        species_counts[key] = species_counts.get(key, 0) + int(count)

    if species_counts:
        best = min(species_counts, key=lambda key: (-species_counts[key], key))
        most_caught_fish = {"species": best.capitalize(), "count": species_counts[best]}
    else:
        most_caught_fish = {"species": "nema podataka", "count": 0}

    return {
        "is_demo": False,
        "top_authors": top_authors,
        "most_caught_fish": most_caught_fish,
        "total_catches": int(total_catches),
    }