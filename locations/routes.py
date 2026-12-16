from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from auth.decorators import role_required
from auth.image_utils import ImageError, delete_local_image, save_image
from locations.cache import invalidate_location_caches
from locations.validation import validate_location
from models import Catch, Comment, Favorite, Follow, Location, Rating, User, db


locations_bp = Blueprint("locations", __name__, url_prefix="/locations")

MAX_PER_PAGE = 100


def location_to_dict(location, author, average_rating, ratings_count, favorites_count):
    return {
        "id": location.id,
        "name": location.name,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "water_type": location.water_type,
        "target_fish": location.target_fish,
        "season": location.season,
        "time_of_day": location.time_of_day,
        "recommended_duration_hours": location.recommended_duration_hours,
        "difficulty": location.difficulty,
        "recommended_anglers": location.recommended_anglers,
        "equipment": location.equipment,
        "technique": location.technique,
        "image_url": location.image_url,
        "tags": location.tags,
        "created_at": location.created_at.isoformat(),
        "updated_at": location.updated_at.isoformat(),
        "author": {
            "id": author.id,
            "first_name": author.first_name,
            "last_name": author.last_name,
            "profile_image_url": author.profile_image_url,
        },
        "average_rating": (
            round(float(average_rating), 2) if average_rating is not None else None
        ),
        "ratings_count": ratings_count,
        "favorites_count": favorites_count,
    }


def rating_and_favorite_stats(location_ids):
    """Prosečna ocena, broj ocena i broj omiljenih za više lokacija sa 2 upita."""
    if not location_ids:
        return {}, {}

    ratings = {
        location_id: (average, count)
        for location_id, average, count in db.session.execute(
            db.select(
                Rating.location_id,
                db.func.avg(Rating.value),
                db.func.count(Rating.id),
            )
            .where(Rating.location_id.in_(location_ids))
            .group_by(Rating.location_id)
        )
    }
    favorites = {
        location_id: count
        for location_id, count in db.session.execute(
            db.select(Favorite.location_id, db.func.count(Favorite.id))
            .where(Favorite.location_id.in_(location_ids))
            .group_by(Favorite.location_id)
        )
    }
    return ratings, favorites


def serialize_locations(rows):
    """rows je lista (Location, User) parova. Vraća listu rečnika za JSON."""
    ratings, favorites = rating_and_favorite_stats([location.id for location, _ in rows])

    return [
        location_to_dict(
            location,
            author,
            ratings.get(location.id, (None, 0))[0],
            ratings.get(location.id, (None, 0))[1],
            favorites.get(location.id, 0),
        )
        for location, author in rows
    ]


def get_owned_location(location_id):
    """Vraća (lokacija, None) ili (None, odgovor sa greškom) za izmenu i brisanje."""
    location = db.session.get(Location, location_id)
    if location is None:
        return None, (jsonify({"error": "Lokacija nije pronađena."}), 404)

    if location.author_id != int(get_jwt_identity()):
        return None, (
            jsonify({"error": "Lokaciju može da menja samo njen autor."}),
            403,
        )

    return location, None


@locations_bp.post("")
@role_required("author")
def create_location():
    cleaned, error = validate_location(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400

    location = Location(author_id=int(get_jwt_identity()), **cleaned)
    db.session.add(location)
    db.session.commit()

    invalidate_location_caches()

    author = db.session.get(User, location.author_id)
    return jsonify(serialize_locations([(location, author)])[0]), 201


@locations_bp.get("")
@jwt_required()
def list_locations():
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
        author_id = request.args.get("author_id")
        author_id = int(author_id) if author_id is not None else None
    except ValueError:
        return jsonify({"error": "page, per_page i author_id moraju biti celi brojevi."}), 400

    if page < 1 or not 1 <= per_page <= MAX_PER_PAGE:
        return jsonify({"error": f"page mora biti 1 ili više, a per_page od 1 do {MAX_PER_PAGE}."}), 400

    query = db.select(Location, User).join(User, Location.author_id == User.id)

    search = request.args.get("q", "").strip()
    if search:
        query = query.where(
            db.func.lower(Location.name).contains(search.lower(), autoescape=True)
        )

    water_type = request.args.get("water_type")
    if water_type:
        query = query.where(Location.water_type == water_type)

    difficulty = request.args.get("difficulty")
    if difficulty:
        query = query.where(Location.difficulty == difficulty)

    if author_id is not None:
        query = query.where(Location.author_id == author_id)

    total = db.session.scalar(db.select(db.func.count()).select_from(query.subquery()))

    rows = db.session.execute(
        query.order_by(Location.created_at.desc(), Location.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()

    return jsonify({
        "items": serialize_locations(rows),
        "page": page,
        "per_page": per_page,
        "total": total,
    }), 200


@locations_bp.get("/<int:location_id>")
@jwt_required()
def get_location(location_id):
    row = db.session.execute(
        db.select(Location, User)
        .join(User, Location.author_id == User.id)
        .where(Location.id == location_id)
    ).first()

    if row is None:
        return jsonify({"error": "Lokacija nije pronađena."}), 404

    data = serialize_locations([tuple(row)])[0]

    # Šta je trenutni korisnik uradio sa lokacijom (za prikaz na stranici).
    user_id = int(get_jwt_identity())
    my_rating = db.session.scalar(
        db.select(Rating.value).where(
            Rating.location_id == location_id,
            Rating.user_id == user_id,
        )
    )
    data["my_rating"] = my_rating
    data["is_favorite"] = db.session.scalar(
        db.select(Favorite.id).where(
            Favorite.location_id == location_id,
            Favorite.user_id == user_id,
        )
    ) is not None
    data["is_following"] = db.session.scalar(
        db.select(Follow.id).where(
            Follow.location_id == location_id,
            Follow.user_id == user_id,
        )
    ) is not None

    return jsonify(data), 200


@locations_bp.route("/<int:location_id>", methods=["PATCH", "PUT"])
@role_required("author")
def update_location(location_id):
    location, error_response = get_owned_location(location_id)
    if error_response:
        return error_response

    cleaned, error = validate_location(request.get_json(silent=True), partial=True)
    if error:
        return jsonify({"error": error}), 400

    for field, value in cleaned.items():
        setattr(location, field, value)
    db.session.commit()

    invalidate_location_caches()

    author = db.session.get(User, location.author_id)
    return jsonify(serialize_locations([(location, author)])[0]), 200


@locations_bp.delete("/<int:location_id>")
@role_required("author")
def delete_location(location_id):
    location, error_response = get_owned_location(location_id)
    if error_response:
        return error_response

    # Redovi komentara, ocena i ulova se brišu u bazi (ON DELETE CASCADE), a
    # slike na disku moramo sami.
    image_urls = [location.image_url] + list(
        db.session.scalars(
            db.select(Comment.image_url).where(
                Comment.location_id == location.id,
                Comment.image_url.is_not(None),
            )
        )
    ) + list(
        db.session.scalars(
            db.select(Catch.image_url).where(
                Catch.location_id == location.id,
                Catch.image_url.is_not(None),
            )
        )
    )

    db.session.delete(location)
    db.session.commit()

    for url in image_urls:
        delete_local_image(url)

    invalidate_location_caches()

    return jsonify({"message": "Lokacija je obrisana."}), 200


@locations_bp.post("/<int:location_id>/image")
@role_required("author")
def upload_location_image(location_id):
    location, error_response = get_owned_location(location_id)
    if error_response:
        return error_response

    file = request.files.get("image")
    if file is None or not file.filename:
        return jsonify({"error": "Pošalji sliku u polju 'image'."}), 400

    try:
        new_url = save_image(file)
    except ImageError as error:
        return jsonify({"error": error.message}), error.status_code

    old_url = location.image_url
    location.image_url = new_url
    db.session.commit()

    # Stara slika se briše tek posle uspešnog upisa u bazu.
    delete_local_image(old_url)

    return jsonify({"image_url": new_url}), 200
