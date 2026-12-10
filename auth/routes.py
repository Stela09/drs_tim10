import time
from datetime import date

import redis
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required
from sqlalchemy.exc import IntegrityError

from auth.password_utils import hash_password, verify_password
from models import User, db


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

    max_lengths = {
        "first_name": 100,
        "last_name": 100,
        "gender": 30,
        "country": 100,
        "street": 150,
        "house_number": 30,
    }
    if any(len(data[field].strip()) > limit for field, limit in max_lengths.items()):
        return jsonify({"error": "Neko od polja je predugačko."}), 400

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
    if not email:
        return jsonify({"error": "Unesi email i lozinku."}), 400

    redis_client = current_app.extensions["redis_client"]
    failure_key = f"auth:login-failures:{email}"
    lock_key = f"auth:login-lock:{email}"

    try:
        if redis_client.exists(lock_key):
            retry_after = max(redis_client.ttl(lock_key), 1)
            return (
                jsonify({"error": "Prijava je privremeno blokirana."}),
                429,
                {"Retry-After": str(retry_after)},
            )
    except redis.exceptions.RedisError:
        return jsonify({"error": "Provera prijave trenutno nije dostupna."}), 503

    user = db.session.scalars(
        db.select(User).filter_by(email=email)
    ).first()

    if not user or not verify_password(password, user.password_hash):
        try:
            attempts = redis_client.incr(failure_key)
            redis_client.expire(failure_key, 900)

            if attempts >= 3:
                redis_client.set(lock_key, "1", ex=900)
                redis_client.delete(failure_key)
                return jsonify({"error": "Prijava je blokirana na 15 minuta."}), 429
        except redis.exceptions.RedisError:
            return jsonify({"error": "Provera prijave trenutno nije dostupna."}), 503

        return jsonify({"error": "Email ili lozinka nisu ispravni."}), 401

    try:
        redis_client.delete(failure_key)
    except redis.exceptions.RedisError:
        return jsonify({"error": "Prijava trenutno nije dostupna."}), 503

    access_token = create_access_token(identity=str(user.id))
    return jsonify({"access_token": access_token}), 200


@auth_bp.post("/logout")
@jwt_required()
def logout():
    claims = get_jwt()
    token_ttl = int(claims["exp"] - time.time())

    if token_ttl <= 0:
        return jsonify({"message": "Token je već istekao."}), 200

    redis_client = current_app.extensions["redis_client"]

    try:
        redis_client.set(
            f"jwt:revoked:{claims['jti']}",
            "1",
            ex=token_ttl,
        )
    except redis.exceptions.RedisError:
        return jsonify({"error": "Odjava trenutno nije dostupna."}), 503

    return jsonify({"message": "Uspešna odjava."}), 200