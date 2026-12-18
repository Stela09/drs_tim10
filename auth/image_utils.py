"""Nove slike se čuvaju u PostgreSQL-u. Stari lokalni fajlovi ostaju čitljivi."""
import re
from models import UploadedImage, db
import os
import uuid
from io import BytesIO

from flask import Blueprint, Response, abort, send_from_directory
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}

uploads_bp = Blueprint("uploads", __name__)


class ImageError(Exception):
    """Slika nije ispravna. Poruka je spremna za prikaz korisniku."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def upload_dir():
    return os.path.abspath(os.getenv("UPLOAD_DIR", "uploads"))


def save_image(file_storage):
    """Proverava sliku i čuva je. Vraća URL pod kojim je slika dostupna."""
    data = file_storage.stream.read(MAX_IMAGE_BYTES + 1)

    if not data:
        raise ImageError("Fajl je prazan.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageError("Slika je prevelika (najviše 5 MB).", 413)

    # Tip određujemo po sadržaju, ne po nazivu fajla ili Content-Type zaglavlju,
    # jer njih klijent može da lažira.
    try:
        with Image.open(BytesIO(data)) as image:
            image_format = image.format
            image.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise ImageError("Fajl nije ispravna slika.")

    extension = ALLOWED_FORMATS.get(image_format)
    if extension is None:
        raise ImageError("Dozvoljeni formati su JPG, PNG i WEBP.")

    filename = f"{uuid.uuid4().hex}.{extension}"
    url = f"/uploads/{filename}"
    mime = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
    # Pozivalac potvrđuje i sliku i promenu URL-a u istoj transakciji.
    db.session.add(UploadedImage(url=url, mime_type=mime[extension], data=data))
    return url


def valid_filename(filename):
    return re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", filename) is not None


def delete_local_image(url):
    """Samo za stare fajlove. PostgreSQL okidač uklanja slike iz baze."""
    if not isinstance(url, str) or not url.startswith("/uploads/"):
        return

    filename = url.removeprefix("/uploads/")
    if not valid_filename(filename):
        return
    path = os.path.join(upload_dir(), filename)
    try:
        os.remove(path)
    except OSError:
        pass


@uploads_bp.get("/uploads/<filename>")
def serve_image(filename):
    # Javno dostupno, jer slike vide i drugi korisnici (npr. profil autora).
    if not valid_filename(filename):
        abort(404)
    image = db.session.get(UploadedImage, "/uploads/" + filename)
    if image is not None:
        return Response(image.data, mimetype=image.mime_type,
                        headers={"X-Content-Type-Options": "nosniff"})
    return send_from_directory(upload_dir(), filename)
