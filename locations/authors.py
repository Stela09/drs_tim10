"""
Profil autora i keširane liste (popularne lokacije, top autori).

Popularnost lokacije = broj ocena + broj dodavanja u omiljene (više je bolje),
pa prosečna ocena. Top autori = prosečna ocena svih ocena na njihovim
lokacijama (samo autori sa bar jednom ocenom), pa broj ocena.

Keš: cache:popular_locations i cache:top_authors, TTL 300 s. Briše ih
invalidate_location_caches() iz locations/cache.py. Ako Redis ne radi, liste
se računaju direktno iz baze.
"""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from locations.cache import (
    POPULAR_LOCATIONS_KEY,
    TOP_AUTHORS_KEY,
    get_cached,
    set_cached,
)
from locations.routes import serialize_locations
from models import Catch, Favorite, Location, Rating, User, db


authors_bp = Blueprint("authors", __name__)

TOP_LIMIT = 10


def compute_popular_locations():
    ratings_count = (
        db.select(Rating.location_id, db.func.count(Rating.id).label("n"))
        .group_by(Rating.location_id)
        .subquery()
    )
    favorites_count = (
        db.select(Favorite.location_id, db.func.count(Favorite.id).label("n"))
        .group_by(Favorite.location_id)
        .subquery()
    )
    average = (
        db.select(Rating.location_id, db.func.avg(Rating.value).label("avg"))
        .group_by(Rating.location_id)
        .subquery()
    )

    score = db.func.coalesce(ratings_count.c.n, 0) + db.func.coalesce(favorites_count.c.n, 0)

    rows = db.session.execute(
        db.select(Location, User)
        .join(User, Location.author_id == User.id)
        .outerjoin(ratings_count, ratings_count.c.location_id == Location.id)
        .outerjoin(favorites_count, favorites_count.c.location_id == Location.id)
        .outerjoin(average, average.c.location_id == Location.id)
        .where(score > 0)
        .order_by(score.desc(), db.func.coalesce(average.c.avg, 0).desc(), Location.id)
        .limit(TOP_LIMIT)
    ).all()

    return serialize_locations([tuple(row) for row in rows])


def compute_top_authors():
    rows = db.session.execute(
        db.select(
            User,
            db.func.avg(Rating.value),
            db.func.count(Rating.id),
            db.func.count(db.distinct(Location.id)),
        )
        .join(Location, Location.author_id == User.id)
        .join(Rating, Rating.location_id == Location.id)
        .group_by(User.id)
        .order_by(
            db.func.avg(Rating.value).desc(),
            db.func.count(Rating.id).desc(),
            User.id,
        )
        .limit(TOP_LIMIT)
    ).all()

    return [
        {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "profile_image_url": user.profile_image_url,
            "average_rating": round(float(average), 2),
            "ratings_count": ratings,
            "locations_count": locations,
        }
        for user, average, ratings, locations in rows
    ]


def heaviest_catch_of_author(author_id):
    """Najteža riba uhvaćena na bilo kojoj lokaciji autora, ili None."""
    row = db.session.execute(
        db.select(Catch, Location, User)
        .join(Location, Catch.location_id == Location.id)
        .join(User, Catch.user_id == User.id)
        .where(Location.author_id == author_id)
        .order_by(Catch.weight_kg.desc(), Catch.id)
        .limit(1)
    ).first()
    if row is None:
        return None

    catch, location, angler = row
    return {
        "id": catch.id,
        "species": catch.species,
        "weight_kg": catch.weight_kg,
        "length_cm": catch.length_cm,
        "caught_on": catch.caught_on.isoformat(),
        "image_url": catch.image_url,
        "location_id": location.id,
        "location_name": location.name,
        "user": {"id": angler.id, "first_name": angler.first_name, "last_name": angler.last_name},
    }


@authors_bp.get("/locations/popular")
@jwt_required()
def popular_locations():
    data = get_cached(POPULAR_LOCATIONS_KEY)
    if data is None:
        data = compute_popular_locations()
        set_cached(POPULAR_LOCATIONS_KEY, data)

    return jsonify(data), 200


@authors_bp.get("/authors/top")
@jwt_required()
def top_authors():
    data = get_cached(TOP_AUTHORS_KEY)
    if data is None:
        data = compute_top_authors()
        set_cached(TOP_AUTHORS_KEY, data)

    return jsonify(data), 200


@authors_bp.get("/authors/<int:author_id>")
@jwt_required()
def author_profile(author_id):
    author = db.session.get(User, author_id)
    if author is None:
        return jsonify({"error": "Autor nije pronađen."}), 404

    # Profil imaju samo autori (ili neko ko je ranije postavio lokacije).
    has_locations = db.session.scalar(
        db.select(Location.id).where(Location.author_id == author_id).limit(1)
    ) is not None
    if author.role != "author" and not has_locations:
        return jsonify({"error": "Korisnik nije autor."}), 404

    rows = db.session.execute(
        db.select(Location, User)
        .join(User, Location.author_id == User.id)
        .where(Location.author_id == author_id)
        .order_by(Location.created_at.desc(), Location.id.desc())
    ).all()
    locations = serialize_locations([tuple(row) for row in rows])

    average, ratings_count = db.session.execute(
        db.select(db.func.avg(Rating.value), db.func.count(Rating.id))
        .join(Location, Rating.location_id == Location.id)
        .where(Location.author_id == author_id)
    ).one()

    return jsonify({
        "id": author.id,
        "first_name": author.first_name,
        "last_name": author.last_name,
        "profile_image_url": author.profile_image_url,
        "joined_at": author.created_at.isoformat(),
        "locations_count": len(locations),
        "average_rating": round(float(average), 2) if average is not None else None,
        "ratings_count": ratings_count,
        "heaviest_catch": heaviest_catch_of_author(author_id),
        "locations": locations,
    }), 200
