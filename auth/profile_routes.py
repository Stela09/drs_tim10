from datetime import date

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError

from auth.image_utils import ImageError, delete_local_image, save_image
from auth.password_utils import hash_password, verify_password
from models import User, db


profile_bp = Blueprint("profile", __name__, url_prefix="/auth")


@profile_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    return jsonify({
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
    }), 200


@profile_bp.patch("/me")
@jwt_required()
def update_me():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Unesi podatke za izmenu."}), 400

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    text_fields = {
        "first_name": 100,
        "last_name": 100,
        "email": 255,
        "gender": 30,
        "country": 100,
        "street": 150,
        "house_number": 30,
    }
    allowed_fields = set(text_fields) | {"date_of_birth"}

    if any(field not in allowed_fields for field in data):
        return jsonify({"error": "Neko od polja ne može da se menja ovom rutom."}), 400

    for field, max_length in text_fields.items():
        if field not in data:
            continue

        value = data[field]
        if not isinstance(value, str) or not value.strip():
            return jsonify({"error": "Tekstualna polja ne smeju biti prazna."}), 400

        value = value.strip()
        if field == "email":
            value = value.lower()
            if "@" not in value:
                return jsonify({"error": "Email nije ispravan."}), 400

            existing_user = db.session.scalars(
                db.select(User).where(
                    User.email == value,
                    User.id != user.id,
                )
            ).first()
            if existing_user:
                return jsonify({"error": "Korisnik sa tim emailom već postoji."}), 409

        if len(value) > max_length:
            return jsonify({"error": f"Polje {field} je predugačko."}), 400

        setattr(user, field, value)

    if "date_of_birth" in data:
        birth_value = data["date_of_birth"]
        if not isinstance(birth_value, str):
            return jsonify({"error": "Datum rođenja mora biti u formatu YYYY-MM-DD."}), 400

        try:
            date_of_birth = date.fromisoformat(birth_value)
        except ValueError:
            return jsonify({"error": "Datum rođenja nije ispravan."}), 400

        if date_of_birth > date.today():
            return jsonify({"error": "Datum rođenja ne može biti u budućnosti."}), 400

        user.date_of_birth = date_of_birth

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Korisnik sa tim emailom već postoji."}), 409

    return jsonify({"message": "Profil je uspešno izmenjen."}), 200


@profile_bp.patch("/me/password")
@jwt_required()
def change_password():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Zahtev mora sadržati JSON podatke."}), 400

    current_password = data.get("current_password")
    new_password = data.get("new_password")

    if not isinstance(current_password, str) or not isinstance(new_password, str):
        return jsonify({"error": "Unesi trenutnu i novu lozinku."}), 400

    if len(new_password) < 8:
        return jsonify({"error": "Lozinka mora imati najmanje 8 znakova."}), 400

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    if not verify_password(current_password, user.password_hash):
        return jsonify({"error": "Trenutna lozinka nije ispravna."}), 400

    if current_password == new_password:
        return jsonify({"error": "Nova lozinka mora da se razlikuje od trenutne."}), 400

    user.password_hash = hash_password(new_password)
    db.session.commit()

    return jsonify({"message": "Lozinka je uspešno promenjena."}), 200


@profile_bp.post("/me/image")
@jwt_required()
def upload_profile_image():
    file = request.files.get("image")
    if file is None or not file.filename:
        return jsonify({"error": "Pošalji sliku u polju 'image'."}), 400

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    try:
        new_url = save_image(file)
    except ImageError as error:
        return jsonify({"error": error.message}), error.status_code

    old_url = user.profile_image_url
    user.profile_image_url = new_url
    db.session.commit()

    # Stara slika se briše tek posle uspešnog upisa u bazu.
    delete_local_image(old_url)

    return jsonify({"profile_image_url": new_url}), 200