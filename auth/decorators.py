from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from models import User, db


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @jwt_required()
        def wrapped(*args, **kwargs):
            user = db.session.get(User, int(get_jwt_identity()))

            if user is None:
                return jsonify({"error": "Korisnik nije pronađen."}), 404

            if user.role not in roles:
                return jsonify({"error": "Nemaš potrebnu ulogu."}), 403

            return view(*args, **kwargs)

        return wrapped

    return decorator


admin_required = role_required("admin")