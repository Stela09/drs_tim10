"""
Čuvanje i posluživanje slika (za sada lokalno, u folderu UPLOAD_DIR).

PRIVREMENO REŠENJE: kad Osoba 4 završi zajednički upload (Cloudinary ili baza),
menja se samo funkcija save_image(): treba da vrati javni URL slike. Rute
koje je pozivaju (npr. POST /auth/me/image) ostaju iste.

Upotreba:
    url = save_image(request.files["image"])   # baca ImageError ako slika nije ispravna
"""
import os
import uuid
from io import BytesIO

from flask import Blueprint, abort, send_from_directory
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
    os.makedirs(upload_dir(), exist_ok=True)
    with open(os.path.join(upload_dir(), filename), "wb") as out:
        out.write(data)

    return f"/uploads/{filename}"


def delete_local_image(url):
    """Briše sliku koju je sačuvala save_image(). Spoljašnje URL-ove ignoriše."""
    if not isinstance(url, str) or not url.startswith("/uploads/"):
        return

    filename = os.path.basename(url)
    path = os.path.join(upload_dir(), filename)
    try:
        os.remove(path)
    except OSError:
        pass


@uploads_bp.get("/uploads/<filename>")
def serve_image(filename):
    # Javno dostupno, jer slike vide i drugi korisnici (npr. profil autora).
    if os.path.basename(filename) != filename:
        abort(404)
    return send_from_directory(upload_dir(), filename)