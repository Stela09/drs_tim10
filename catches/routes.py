"""
Dnevnik ulova (Osoba 3).

    POST   /locations/<id>/catches          zabeleži ulov (svaki prijavljen korisnik)
    GET    /locations/<id>/catches          lista ulova sa lokacije (?page=&per_page=)
    GET    /locations/<id>/catches/record   rekordni ulov (najteža riba) ili null
    GET    /catches/mine                    moji zapisi
    GET    /catches/<id>                    jedan zapis (samo vlasnik)
    PATCH  /catches/<id>                    izmena (samo vlasnik)
    DELETE /catches/<id>                    brisanje (samo vlasnik)
    POST   /catches/<id>/image              slika ulova (samo vlasnik, opciono)
"""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from auth.image_utils import ImageError, delete_local_image, save_image
from catches.validation import validate_catch
from locations.followers import notify_followers
from models import Catch, Location, User, db


catches_bp = Blueprint("catches", __name__)

MAX_PER_PAGE = 100


def catch_to_dict(catch, user):
    return {
        "id": catch.id,
        "location_id": catch.location_id,
        "species": catch.species,
        "weight_kg": catch.weight_kg,
        "length_cm": catch.length_cm,
        "caught_on": catch.caught_on.isoformat(),
        "image_url": catch.image_url,
        "created_at": catch.created_at.isoformat(),
        "user": {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "profile_image_url": user.profile_image_url,
        },
    }


def get_owned_catch(catch_id):
    """Vraća (ulov, None) ili (None, odgovor sa greškom). Zapis vidi samo vlasnik."""
    catch = db.session.get(Catch, catch_id)
    if catch is None:
        return None, (jsonify({"error": "Ulov nije pronađen."}), 404)

    if catch.user_id != int(get_jwt_identity()):
        return None, (jsonify({"error": "Ulov može da menja samo onaj ko ga je zabeležio."}), 403)

    return catch, None


def location_or_404(location_id):
    location = db.session.get(Location, location_id)
    if location is None:
        return None, (jsonify({"error": "Lokacija nije pronađena."}), 404)
    return location, None


@catches_bp.post("/locations/<int:location_id>/catches")
@jwt_required()
def create_catch(location_id):
    location, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    cleaned, error = validate_catch(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    catch = Catch(user_id=user.id, location_id=location.id, **cleaned)
    db.session.add(catch)
    db.session.commit()

    # Obaveštenje pratiocima (WebSocket). Onaj ko je zabeležio ulov ga ne dobija.
    notify_followers(
        location.id,
        {
            "catch_id": catch.id,
            "species": catch.species,
            "weight_kg": catch.weight_kg,
            "length_cm": catch.length_cm,
            "user": f"{user.first_name} {user.last_name}",
        },
        exclude_user_id=user.id,
    )

    return jsonify(catch_to_dict(catch, user)), 201


@catches_bp.get("/locations/<int:location_id>/catches")
@jwt_required()
def list_location_catches(location_id):
    _, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
    except ValueError:
        return jsonify({"error": "page i per_page moraju biti celi brojevi."}), 400

    if page < 1 or not 1 <= per_page <= MAX_PER_PAGE:
        return jsonify({"error": f"page mora biti 1 ili više, a per_page od 1 do {MAX_PER_PAGE}."}), 400

    query = (
        db.select(Catch, User)
        .join(User, Catch.user_id == User.id)
        .where(Catch.location_id == location_id)
    )
    total = db.session.scalar(db.select(db.func.count()).select_from(query.subquery()))

    rows = db.session.execute(
        query.order_by(Catch.caught_on.desc(), Catch.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()

    return jsonify({
        "items": [catch_to_dict(catch, user) for catch, user in rows],
        "page": page,
        "per_page": per_page,
        "total": total,
    }), 200


@catches_bp.get("/locations/<int:location_id>/catches/record")
@jwt_required()
def location_record_catch(location_id):
    _, error_response = location_or_404(location_id)
    if error_response:
        return error_response

    # Rekord je najteža riba; kod iste težine pobeđuje raniji zapis.
    row = db.session.execute(
        db.select(Catch, User)
        .join(User, Catch.user_id == User.id)
        .where(Catch.location_id == location_id)
        .order_by(Catch.weight_kg.desc(), Catch.id.asc())
        .limit(1)
    ).first()

    return jsonify({"record": catch_to_dict(*row) if row else None}), 200


@catches_bp.get("/catches/mine")
@jwt_required()
def my_catches():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    rows = db.session.execute(
        db.select(Catch, Location.name)
        .join(Location, Catch.location_id == Location.id)
        .where(Catch.user_id == user.id)
        .order_by(Catch.caught_on.desc(), Catch.id.desc())
    ).all()

    return jsonify({
        "items": [{**catch_to_dict(c, user), "location_name": name} for c, name in rows]
    }), 200


@catches_bp.get("/catches/<int:catch_id>")
@jwt_required()
def get_catch(catch_id):
    catch, error_response = get_owned_catch(catch_id)
    if error_response:
        return error_response

    return jsonify(catch_to_dict(catch, db.session.get(User, catch.user_id))), 200


@catches_bp.route("/catches/<int:catch_id>", methods=["PATCH", "PUT"])
@jwt_required()
def update_catch(catch_id):
    catch, error_response = get_owned_catch(catch_id)
    if error_response:
        return error_response

    cleaned, error = validate_catch(request.get_json(silent=True), partial=True)
    if error:
        return jsonify({"error": error}), 400

    for field, value in cleaned.items():
        setattr(catch, field, value)
    db.session.commit()

    return jsonify(catch_to_dict(catch, db.session.get(User, catch.user_id))), 200


@catches_bp.delete("/catches/<int:catch_id>")
@jwt_required()
def delete_catch(catch_id):
    catch, error_response = get_owned_catch(catch_id)
    if error_response:
        return error_response

    image_url = catch.image_url
    db.session.delete(catch)
    db.session.commit()

    delete_local_image(image_url)

    return jsonify({"message": "Ulov je obrisan."}), 200


@catches_bp.post("/catches/<int:catch_id>/image")
@jwt_required()
def upload_catch_image(catch_id):
    catch, error_response = get_owned_catch(catch_id)
    if error_response:
        return error_response

    file = request.files.get("image")
    if file is None or not file.filename:
        return jsonify({"error": "Pošalji sliku u polju 'image'."}), 400

    try:
        new_url = save_image(file)
    except ImageError as error:
        return jsonify({"error": error.message}), error.status_code

    old_url = catch.image_url
    catch.image_url = new_url
    db.session.commit()

    # Stara slika se briše tek posle uspešnog upisa u bazu.
    delete_local_image(old_url)

    return jsonify({"image_url": new_url}), 200
