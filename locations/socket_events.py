import redis
from flask import current_app
from flask_jwt_extended import decode_token
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_socketio import join_room
from jwt.exceptions import PyJWTError

from extensions import socketio
from locations.followers import NOTIFICATIONS_NAMESPACE, user_room
from models import User, db


@socketio.on("connect", namespace=NOTIFICATIONS_NAMESPACE)
def notifications_socket_connect(auth):
    """Prijavljeni korisnik ulazi u svoju sobu i prima obaveštenja o lokacijama koje prati."""
    if not isinstance(auth, dict):
        return False

    access_token = auth.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        return False

    try:
        claims = decode_token(access_token)
    except (JWTExtendedException, PyJWTError):
        return False

    if claims.get("type") != "access":
        return False

    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        return False

    if db.session.get(User, user_id) is None:
        return False

    token_id = claims.get("jti")
    if not isinstance(token_id, str) or not token_id:
        return False

    redis_client = current_app.extensions.get("redis_client")
    if redis_client is None:
        return False

    try:
        if redis_client.exists(f"jwt:revoked:{token_id}") > 0:
            return False
    except redis.exceptions.RedisError:
        return False

    join_room(user_room(user_id), namespace=NOTIFICATIONS_NAMESPACE)
