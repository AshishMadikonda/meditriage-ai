from datetime import datetime, timezone
import secrets
import string

from app.models import AuditLog


def make_code(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    suffix = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(5))
    return f"{prefix}-{stamp}-{suffix}"


def record_audit(db, actor_id, action, entity_type, entity_id, detail=None):
    db.add(AuditLog(actor_id=actor_id, action=action, entity_type=entity_type, entity_id=str(entity_id), detail=detail or {}))
