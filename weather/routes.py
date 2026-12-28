"""
    GET /locations/<id>/forecast    prognoza za 5 dana sa ocenom povoljnosti (JWT)

Odgovor 200: available, stale, notice, fetched_at, current, days[], circuit.
Ako prognoza nije dostupna (API ne radi i nema keša), odgovor je 503 sa
{"available": false, "error": "..."}; klijent treba da prikaže poruku i da
ostatak stranice prikaže normalno.
"""
from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import jwt_required

from models import Location, db
from weather.service import WeatherUnavailable, get_forecast

weather_bp = Blueprint("weather", __name__)


@weather_bp.get("/locations/<int:location_id>/forecast")
@jwt_required()
def location_forecast(location_id):
    location = db.session.get(Location, location_id)
    if location is None:
        return jsonify({"error": "Lokacija nije pronađena."}), 404

    try:
        forecast = get_forecast(
            current_app.extensions["redis_client"], location.latitude, location.longitude
        )
    except WeatherUnavailable as error:
        return jsonify({"available": False, "error": str(error)}), 503

    return jsonify({
        "location": {
            "id": location.id,
            "name": location.name,
            "latitude": location.latitude,
            "longitude": location.longitude,
        },
        **forecast,
    }), 200
