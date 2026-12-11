from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from auth.decorators import admin_required
from extensions import socketio
from models import AuthorRequest, User, db
from workers.email_queue import send_email_async


author_bp = Blueprint("author_requests", __name__, url_prefix="/auth")


@author_bp.post("/author-request")
@jwt_required()
def submit_author_request():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    if user.role != "fisherman":
        return jsonify({"error": "Zahtev može poslati korisnik sa ulogom ribolovca."}), 403

    existing = db.session.scalars(
        db.select(AuthorRequest).filter_by(user_id=user.id, status="pending")
    ).first()
    if existing:
        return jsonify({"error": "Već imaš zahtev na čekanju."}), 409

    author_request = AuthorRequest(user_id=user.id)
    db.session.add(author_request)
    db.session.commit()

    socketio.emit(
        "author_request_created",
        {
            "request_id": author_request.id,
            "user_id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
        },
        to="admins",
        namespace="/admin",
    )

    return jsonify({
        "message": "Zahtev za ulogu autora poslat je administratoru."
    }), 201


@author_bp.get("/admin/author-requests")
@admin_required
def list_author_requests():
    rows = db.session.execute(
        db.select(AuthorRequest, User)
        .join(User, AuthorRequest.user_id == User.id)
        .where(AuthorRequest.status == "pending")
        .order_by(AuthorRequest.requested_at)
    ).all()

    return jsonify([
        {
            "request_id": author_request.id,
            "user_id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "requested_at": author_request.requested_at.isoformat(),
        }
        for author_request, user in rows
    ]), 200


@author_bp.post("/admin/author-requests/<int:request_id>/decision")
@admin_required
def decide_author_request(request_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Zahtev mora sadržati JSON podatke."}), 400

    decision = data.get("decision")
    if decision not in ("approved", "rejected"):
        return jsonify({"error": "Odluka mora biti approved ili rejected."}), 400

    reason = data.get("reason")
    if decision == "rejected" and (
        not isinstance(reason, str) or not reason.strip()
    ):
        return jsonify({"error": "Za odbijanje je potreban razlog."}), 400

    author_request = db.session.get(AuthorRequest, request_id)
    if author_request is None:
        return jsonify({"error": "Zahtev nije pronađen."}), 404

    if author_request.status != "pending":
        return jsonify({"error": "Zahtev više nije na čekanju."}), 409

    user = db.session.get(User, author_request.user_id)
    if user is None:
        return jsonify({"error": "Korisnik nije pronađen."}), 404

    author_request.status = decision
    author_request.reviewed_by_id = int(get_jwt_identity())
    author_request.reviewed_at = db.func.now()

    if decision == "approved":
        user.role = "author"
        author_request.rejection_reason = None
    else:
        author_request.rejection_reason = reason.strip()

    db.session.commit()

    if decision == "approved":
        send_email_async(
            user.email,
            "Tvoj zahtev za ulogu autora je odobren",
            f"Zdravo {user.first_name},\n\n"
            "Administrator je odobrio tvoj zahtev. Sada možeš da postavljaš "
            "nove ribolovne lokacije na platformu.\n",
        )
    else:
        send_email_async(
            user.email,
            "Tvoj zahtev za ulogu autora je odbijen",
            f"Zdravo {user.first_name},\n\n"
            "Administrator je odbio tvoj zahtev za ulogu autora.\n"
            f"Razlog: {author_request.rejection_reason}\n",
        )

    return jsonify({
        "request_id": author_request.id,
        "status": author_request.status,
    }), 200