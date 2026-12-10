from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy.exc import IntegrityError

from auth.password_utils import hash_password, verify_password
from models import User, db
from datetime import date


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Zahtev mora sadržati JSON podatke."}), 400

    text_fields = (
        "first_name",
        "last_name",
        "email",
        "gender",
        "country",
        "street",
        "house_number",
    )

    if any(
        not isinstance(data.get(field), str) or not data[field].strip()
        for field in text_fields
    ):
        return jsonify({"error": "Popuni sva obavezna polja."}), 400

    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"error": "Lozinka mora imati najmanje 8 znakova."}), 400

    email = data["email"].strip().lower()
    if "@" not in email or len(email) > 255:
        return jsonify({"error": "Email nije ispravan."}), 400

    birth_value = data.get("date_of_birth")
    if not isinstance(birth_value, str):
        return jsonify({"error": "Unesi datum rođenja u formatu YYYY-MM-DD."}), 400

    try:
        date_of_birth = date.fromisoformat(birth_value)
    except ValueError:
        return jsonify({"error": "Datum rođenja nije ispravan."}), 400

    if date_of_birth > date.today():
        return jsonify({"error": "Datum rođenja ne može biti u budućnosti."}), 400

    existing_user = db.session.scalars(
        db.select(User).filter_by(email=email)
    ).first()

    if existing_user:
        return jsonify({"error": "Korisnik sa tim emailom već postoji."}), 409

    user = User(
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        email=email,
        password_hash=hash_password(password),
        date_of_birth=date_of_birth,
        gender=data["gender"].strip(),
        country=data["country"].strip(),
        street=data["street"].strip(),
        house_number=data["house_number"].strip(),
    )
    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Korisnik sa tim emailom već postoji."}), 409

    return jsonify({"message": "Registracija je uspešna."}), 201    


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Zahtev mora sadržati JSON podatke."}), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Unesi email i lozinku."}), 400

    email = email.strip().lower()

    user = db.session.scalars(
        db.select(User).filter_by(email=email)
    ).first()

    if not user or not verify_password(password, user.password_hash):
        return jsonify({"error": "Email ili lozinka nisu ispravni."}), 401

    access_token = create_access_token(identity=str(user.id))

    return jsonify({"access_token": access_token}), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    return jsonify({"id": user.id, "email": user.email}), 200