import os

from dotenv import load_dotenv
from flask import Flask
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate

from models import db
from auth.routes import auth_bp


load_dotenv()


def create_app():
    app = Flask(__name__)

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL nije podešen u .env fajlu.")

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    jwt_secret_key = os.getenv("JWT_SECRET_KEY")
    if not jwt_secret_key:
        raise RuntimeError("JWT_SECRET_KEY nije podešen u .env fajlu.")

    app.config["JWT_SECRET_KEY"] = jwt_secret_key

    db.init_app(app)
    Migrate(app, db)
    JWTManager(app)
    app.register_blueprint(auth_bp)

    return app


app = create_app()