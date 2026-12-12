import redis
from flask import current_app
from flask_jwt_extended import decode_token
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_socketio import join_room
from jwt.exceptions import PyJWTError

from extensions import socketio
from models import User, db


@socketio.on("connect", namespace="/admin")
def admin_socket_connect(auth):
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

    user = db.session.get(User, user_id)
    if user is None or user.role != "admin":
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

    join_room("admins", namespace="/admin")