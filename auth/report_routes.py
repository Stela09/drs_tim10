import os
import uuid

import redis
from flask import Blueprint, current_app, jsonify, send_file
from flask_jwt_extended import get_jwt_identity

from auth.decorators import admin_required
from workers.report_queue import (
    enqueue_report, get_report_status, is_valid_report_id, report_path,
)

report_bp = Blueprint("reports", __name__, url_prefix="/admin/reports")


@report_bp.post("")
@admin_required
def create_report():
    """Stavlja izveštaj u red i odmah vraća 202 (HTTP zahtev ne čeka PDF)."""
    report_id = uuid.uuid4().hex

    try:
        enqueue_report(current_app.extensions["redis_client"], report_id, get_jwt_identity())
    except redis.exceptions.RedisError:
        current_app.logger.exception("Izveštaj nije stavljen u red: Redis nije dostupan.")
        return jsonify({"error": "Servis za izveštaje trenutno nije dostupan."}), 503

    return jsonify({"report_id": report_id, "status": "queued"}), 202


@report_bp.get("/<report_id>")
@admin_required
def report_status(report_id):
    if not is_valid_report_id(report_id):
        return jsonify({"error": "Izveštaj nije pronađen."}), 404

    try:
        info = get_report_status(current_app.extensions["redis_client"], report_id)
    except redis.exceptions.RedisError:
        return jsonify({"error": "Servis za izveštaje trenutno nije dostupan."}), 503

    if info is None:
        return jsonify({"error": "Izveštaj nije pronađen."}), 404

    return jsonify({
        "report_id": report_id,
        "status": info.get("status"),
        "created_at": info.get("created_at"),
        "finished_at": info.get("finished_at"),
        "error": info.get("error"),
    }), 200


@report_bp.get("/<report_id>/download")
@admin_required
def download_report(report_id):
    if not is_valid_report_id(report_id):
        return jsonify({"error": "Izveštaj nije pronađen."}), 404

    try:
        info = get_report_status(current_app.extensions["redis_client"], report_id)
    except redis.exceptions.RedisError:
        return jsonify({"error": "Servis za izveštaje trenutno nije dostupan."}), 503

    if info is None:
        return jsonify({"error": "Izveštaj nije pronađen."}), 404

    if info.get("status") != "done":
        return jsonify({"error": "Izveštaj još nije gotov.", "status": info.get("status")}), 409

    path = report_path(report_id)
    if not os.path.isfile(path):
        return jsonify({"error": "Fajl izveštaja nije pronađen."}), 404

    return send_file(
        path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"izvestaj-{report_id[:8]}.pdf",
    )
