from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError

from auth.image_utils import ImageError, delete_local_image, save_image
from locations.cache import invalidate_location_caches
from locations.routes import rating_and_favorite_stats, serialize_locations
from models import Comment, Favorite, Follow, Location, Rating, User, db
from workers.email_queue import send_email_async


interactions_bp = Blueprint("location_interactions", __name__, url_prefix="/locations")

MAX_COMMENT_TITLE = 150
MAX_COMMENT_TEXT = 2000
MAX_PER_PAGE = 100


def location_or_404(location_id):
    location = db.session.get(Location, location_id)
    if location is None:
        return None, (jsonify({"error": "Lokacija nije pronađena."}), 404)

    return location, None


# --- Ocene ---


def rating_summary(location_id):
    ratings, _ = rating_and_favorite_stats([location_id])
    average, count = ratings.get(location_id, (None, 0))

    return {
        "average_rating": round(float(average), 2) if average is not None else None,
        "ratings_count": count,
    }


@interactions_bp.route("/<int:location_id>/rating", methods=["POST", "PUT"])
@jwt_required()
def rate_location(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    user_id = int(get_jwt_identity())
    if location.author_id == user_id:
        return jsonify({"error": "Ne možeš da oceniš sopstvenu lokaciju."}), 403

    data = request.get_json(silent=True)
    value = data.get("value") if isinstance(data, dict) else None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        return jsonify({"error": "Ocena mora biti ceo broj od 1 do 5."}), 400

    rating = db.session.scalars(
        db.select(Rating).filter_by(user_id=user_id, location_id=location_id)
    ).first()
    if rating:
        rating.value = value
    else:
        db.session.add(Rating(user_id=user_id, location_id=location_id, value=value))

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Ocena nije sačuvana, pokušaj ponovo."}), 409

    invalidate_location_caches()

    return jsonify({"my_rating": value, **rating_summary(location_id)}), 200


@interactions_bp.delete("/<int:location_id>/rating")
@jwt_required()
def delete_rating(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    rating = db.session.scalars(
        db.select(Rating).filter_by(
            user_id=int(get_jwt_identity()),
            location_id=location_id,
        )
    ).first()
    if rating:
        db.session.delete(rating)
        db.session.commit()
        invalidate_location_caches()

    return jsonify({"my_rating": None, **rating_summary(location_id)}), 200


# --- Omiljene lokacije ---


def favorites_count(location_id):
    return db.session.scalar(
        db.select(db.func.count(Favorite.id)).where(Favorite.location_id == location_id)
    )


@interactions_bp.post("/<int:location_id>/favorite")
@jwt_required()
def add_favorite(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    user_id = int(get_jwt_identity())
    exists = db.session.scalars(
        db.select(Favorite).filter_by(user_id=user_id, location_id=location_id)
    ).first()

    status = 200
    if exists is None:
        db.session.add(Favorite(user_id=user_id, location_id=location_id))
        try:
            db.session.commit()
            status = 201
        except IntegrityError:
            db.session.rollback()  # već dodato u međuvremenu, isto je kao da postoji
        invalidate_location_caches()

    return jsonify({"is_favorite": True, "favorites_count": favorites_count(location_id)}), status


@interactions_bp.delete("/<int:location_id>/favorite")
@jwt_required()
def remove_favorite(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    favorite = db.session.scalars(
        db.select(Favorite).filter_by(
            user_id=int(get_jwt_identity()),
            location_id=location_id,
        )
    ).first()
    if favorite:
        db.session.delete(favorite)
        db.session.commit()
        invalidate_location_caches()

    return jsonify({"is_favorite": False, "favorites_count": favorites_count(location_id)}), 200


@interactions_bp.get("/favorites")
@jwt_required()
def list_favorites():
    rows = db.session.execute(
        db.select(Location, User)
        .join(Favorite, Favorite.location_id == Location.id)
        .join(User, Location.author_id == User.id)
        .where(Favorite.user_id == int(get_jwt_identity()))
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    ).all()

    return jsonify(serialize_locations([tuple(row) for row in rows])), 200


# --- Praćenje lokacija ---


@interactions_bp.post("/<int:location_id>/follow")
@jwt_required()
def follow_location(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    user_id = int(get_jwt_identity())
    exists = db.session.scalars(
        db.select(Follow).filter_by(user_id=user_id, location_id=location_id)
    ).first()

    status = 200
    if exists is None:
        db.session.add(Follow(user_id=user_id, location_id=location_id))
        try:
            db.session.commit()
            status = 201
        except IntegrityError:
            db.session.rollback()

    return jsonify({"is_following": True}), status


@interactions_bp.delete("/<int:location_id>/follow")
@jwt_required()
def unfollow_location(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    follow = db.session.scalars(
        db.select(Follow).filter_by(
            user_id=int(get_jwt_identity()),
            location_id=location_id,
        )
    ).first()
    if follow:
        db.session.delete(follow)
        db.session.commit()

    return jsonify({"is_following": False}), 200


@interactions_bp.get("/following")
@jwt_required()
def list_following():
    rows = db.session.execute(
        db.select(Location, User)
        .join(Follow, Follow.location_id == Location.id)
        .join(User, Location.author_id == User.id)
        .where(Follow.user_id == int(get_jwt_identity()))
        .order_by(Follow.created_at.desc(), Follow.id.desc())
    ).all()

    return jsonify(serialize_locations([tuple(row) for row in rows])), 200


# --- Komentari ---


def comment_to_dict(comment, author):
    return {
        "id": comment.id,
        "location_id": comment.location_id,
        "title": comment.title,
        "text": comment.text,
        "image_url": comment.image_url,
        "created_at": comment.created_at.isoformat(),
        "author": {
            "id": author.id,
            "first_name": author.first_name,
            "last_name": author.last_name,
            "profile_image_url": author.profile_image_url,
        },
    }


@interactions_bp.get("/<int:location_id>/comments")
@jwt_required()
def list_comments(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
    except ValueError:
        return jsonify({"error": "page i per_page moraju biti celi brojevi."}), 400

    if page < 1 or not 1 <= per_page <= MAX_PER_PAGE:
        return jsonify({"error": f"page mora biti 1 ili više, a per_page od 1 do {MAX_PER_PAGE}."}), 400

    total = db.session.scalar(
        db.select(db.func.count(Comment.id)).where(Comment.location_id == location_id)
    )
    rows = db.session.execute(
        db.select(Comment, User)
        .join(User, Comment.user_id == User.id)
        .where(Comment.location_id == location_id)
        .order_by(Comment.created_at.desc(), Comment.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()

    return jsonify({
        "items": [comment_to_dict(comment, author) for comment, author in rows],
        "page": page,
        "per_page": per_page,
        "total": total,
    }), 200


@interactions_bp.post("/<int:location_id>/comments")
@jwt_required()
def create_comment(location_id):
    """Prima JSON (naslov, tekst) ili multipart/form-data (naslov, tekst i opciono slika u polju 'image')."""
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(data, dict):
        return jsonify({"error": "Zahtev mora sadržati naslov i tekst komentara."}), 400

    title = data.get("title")
    text = data.get("text")
    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "Naslov komentara je obavezan."}), 400
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Tekst komentara je obavezan."}), 400

    title = title.strip()
    text = text.strip()
    if len(title) > MAX_COMMENT_TITLE:
        return jsonify({"error": f"Naslov je predugačak (najviše {MAX_COMMENT_TITLE} znakova)."}), 400
    if len(text) > MAX_COMMENT_TEXT:
        return jsonify({"error": f"Tekst je predugačak (najviše {MAX_COMMENT_TEXT} znakova)."}), 400

    image_url = None
    file = request.files.get("image")
    if file is not None and file.filename:
        try:
            image_url = save_image(file)
        except ImageError as error:
            return jsonify({"error": error.message}), error.status_code

    user_id = int(get_jwt_identity())
    commenter = db.session.get(User, user_id)
    comment = Comment(
        user_id=user_id,
        location_id=location_id,
        title=title,
        text=text,
        image_url=image_url,
    )
    db.session.add(comment)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        delete_local_image(image_url)
        return jsonify({"error": "Komentar nije sačuvan, pokušaj ponovo."}), 409

    # Imejl autoru ide tek posle uspešnog upisa. Autoru ne šaljemo imejl za
    # njegov sopstveni komentar.
    if location.author_id != user_id:
        author = db.session.get(User, location.author_id)
        send_email_async(
            author.email,
            f"Novi komentar na lokaciji {location.name}",
            f"Zdravo {author.first_name},\n\n"
            f"Korisnik {commenter.first_name} {commenter.last_name} ostavio je komentar "
            f"na tvojoj lokaciji \"{location.name}\".\n\n"
            f"Naslov: {title}\n"
            f"Komentar: {text}\n",
        )

    return jsonify(comment_to_dict(comment, commenter)), 201
