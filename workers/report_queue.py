"""
Zajednički deo za PDF izveštaje: red zadataka i status izveštaja u Redis-u.

Flask (auth/report_routes.py) samo stavlja zadatak u red i čita status.
Sam PDF pravi poseban proces (workers/pdf_worker.py).

Status izveštaja je Redis hash "report:<id>" sa poljima:
    status        queued | processing | done | failed
    requested_by  id admina koji je tražio izveštaj
    created_at    ISO vreme
    finished_at   ISO vreme (kad je gotov ili pao)
    error         poruka greške (samo kad je failed)
Hash se briše posle REPORT_TTL_SECONDS.
"""
import os
import re
from datetime import datetime, timezone

import redis

QUEUE_KEY = "queue:reports"
REPORT_TTL_SECONDS = 7 * 24 * 3600

_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def is_valid_report_id(report_id):
    return isinstance(report_id, str) and _ID_RE.match(report_id) is not None


def status_key(report_id):
    return f"report:{report_id}"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def reports_dir():
    """Folder sa gotovim PDF-ovima. Web i worker moraju da gledaju isti folder."""
    return os.path.abspath(os.getenv("REPORTS_DIR", "reports"))


def report_path(report_id):
    return os.path.join(reports_dir(), f"{report_id}.pdf")


def enqueue_report(client, report_id, requested_by):
    """Stavlja zadatak u red. Baca redis.exceptions.RedisError ako Redis ne radi."""
    key = status_key(report_id)
    pipe = client.pipeline()
    pipe.hset(key, mapping={
        "status": "queued",
        "requested_by": str(requested_by),
        "created_at": now_iso(),
    })
    pipe.expire(key, REPORT_TTL_SECONDS)
    pipe.rpush(QUEUE_KEY, report_id)
    pipe.execute()


def get_report_status(client, report_id):
    """Vraća rečnik sa statusom ili None ako izveštaj ne postoji."""
    data = client.hgetall(status_key(report_id))
    return data or None

