import os
from datetime import timedelta

import redis
from dotenv import load_dotenv
from flask import Flask, current_app
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate

import auth.socket_events
from auth.author_routes import author_bp
from auth.profile_routes import profile_bp
from auth.routes import auth_bp
from auth.admin_routes import admin_bp
from auth.image_utils import uploads_bp
from auth.report_routes import report_bp
from extensions import socketio
from locations.routes import locations_bp
import locations.socket_events
from locations.interactions import interactions_bp
from locations.authors import authors_bp
from catches.routes import catches_bp
from weather.routes import weather_bp
from models import db



load_dotenv()

jwt = JWTManager()


@jwt.token_in_blocklist_loader
def token_is_revoked(jwt_header, jwt_payload):
    redis_client = current_app.extensions["redis_client"]

    try:
        key = f"jwt:revoked:{jwt_payload['jti']}"
        return redis_client.exists(key) > 0
    except redis.exceptions.RedisError:
        # Ako Redis ne radi, ne prihvatamo token kao važeći.
        return True


def create_app():
    app = Flask(__name__)

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL nije podešen u .env fajlu.")

    jwt_secret_key = os.getenv("JWT_SECRET_KEY")
    if not jwt_secret_key:
        raise RuntimeError("JWT_SECRET_KEY nije podešen u .env fajlu.")

    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("REDIS_URL nije podešen u .env fajlu.")

    client_url = os.getenv("CLIENT_URL", "http://localhost:5173")

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_SECRET_KEY"] = jwt_secret_key
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=1)

    redis_client = redis.Redis.from_url(redis_url, decode_responses=True)
    app.extensions["redis_client"] = redis_client

    CORS(app, origins=[client_url])

    db.init_app(app)
    Migrate(app, db)
    jwt.init_app(app)
    socketio.init_app(app, cors_allowed_origins=[client_url])

    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(author_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(uploads_bp)
    app.register_blueprint(locations_bp)
    app.register_blueprint(interactions_bp)
    app.register_blueprint(authors_bp)
    app.register_blueprint(catches_bp)
    app.register_blueprint(weather_bp)

    return app


app = create_app()