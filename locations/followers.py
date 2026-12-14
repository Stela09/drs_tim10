"""
Praćenje lokacija i obaveštenja pratiocima u realnom vremenu (WebSocket).

Za Osobu 3 (dnevnik ulova): kad se zabeleži novi ulov, posle commit-a pozovi

    from locations.followers import notify_followers
    notify_followers(
        location_id,
        {"catch_id": catch.id, "species": catch.species, "weight_kg": catch.weight_kg,
         "user": f"{user.first_name} {user.last_name}"},
        exclude_user_id=user.id,   # onaj ko je zabeležio ulov ne dobija obaveštenje
    )

Klijent se povezuje na namespace /notifications i šalje token kao
auth: { access_token: "..." }. Događaj se zove new_catch, a podaci su ono što
si prosledio plus location_id i location_name.
"""
from flask import current_app

from extensions import socketio
from models import Follow, Location, db

NOTIFICATIONS_NAMESPACE = "/notifications"


def user_room(user_id):
    return f"user_{user_id}"


def get_follower_ids(location_id):
    """Vraća listu id-jeva korisnika koji prate lokaciju."""
    return list(
        db.session.scalars(
            db.select(Follow.user_id).where(Follow.location_id == location_id)
        )
    )


def notify_followers(location_id, payload, event="new_catch", exclude_user_id=None):
    """Šalje događaj svakom pratiocu lokacije. Vraća broj obaveštenih.

    Nikada ne baca izuzetak, da problem sa obaveštenjem ne sruši zahtev.
    """
    location = db.session.get(Location, location_id)
    if location is None:
        return 0

    data = {**payload, "location_id": location.id, "location_name": location.name}
    sent = 0

    try:
        for user_id in get_follower_ids(location_id):
            if user_id == exclude_user_id:
                continue

            socketio.emit(
                event,
                data,
                to=user_room(user_id),
                namespace=NOTIFICATIONS_NAMESPACE,
            )
            sent += 1
    except Exception:
        current_app.logger.exception("Obaveštenje pratiocima nije poslato.")

    return sent
