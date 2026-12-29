from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from auth.decorators import admin_required
from locations.cache import invalidate_location_caches
from models import User, db


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def user_to_dict(user):
    # Namerno nema password_hash.
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "date_of_birth": user.date_of_birth.isoformat(),
        "gender": user.gender,
        "country": user.country,
        "street": user.street,
        "house_number": user.house_number,
        "role": user.role,
        "profile_image_url": user.profile_image_url,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def count_locations():
    """Ukupan broj lokacija. Dok model Location ne postoji vraća None.

    Kad Osoba 2 doda model, proveri da se uvozi iz pravog fajla.
    """
    try:
        from models import Location
    except ImportError:
        return None

    return db.session.scalar(db.select(db.func.count()).select_from(Location))


@admin_bp.get("/users")
@admin_required
def list_users():
    query = db.select(User).order_by(User.id)

    role = request.args.get("role")
    if role:
        query = query.where(User.role == role)

    users = db.session.scalars(query).all()
    return jsonify([user_to_dict(user) for user in users]), 200


@admin_bp.get("/stats")
@admin_required
def stats():
    rows = db.session.execute(
        db.select(User.role, db.func.count()).group_by(User.role)
    ).all()
    by_role = {role: count for role, count in rows}

    authors = by_role.get("author", 0)
    fishermen = by_role.get("fisherman", 0)

    return jsonify({
        # Spec: ukupan broj korisnika (autora i ribolovaca).
        "total_users": authors + fishermen,
        "authors": authors,
        "fishermen": fishermen,
        "admins": by_role.get("admin", 0),
        "total_locations": count_locations(),
    }), 200


@admin_bp.delete("/users/<int:user_id>")
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    if user.role == "admin":
        return jsonify({"error": "Admin nalog ne može da se obriše."}), 403

    db.session.delete(user)

    try:
        db.session.commit()
    except IntegrityError:
        # Npr. korisnik još ima lokacije ili ulove koji se ne brišu kaskadno.
        db.session.rollback()
        return jsonify({
            "error": "Nalog ne može da se obriše jer ima povezane podatke."
        }), 409

    # Kaskadno brisanje lokacija, ocena i omiljenih utiče na obe rang-liste.
    invalidate_location_caches()
    return jsonify({"message": "Nalog je obrisan."}), 200