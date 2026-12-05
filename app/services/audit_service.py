from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog


# LIST AUDIT LOGS
def list_audit_logs(
    db: Session,
    entity_type: str | None = None,
    entity_id: int | None = None,
    action: str | None = None,
    performed_by: str | None = None,
    skip: int = 0,
    limit: int = 50
) -> list[AuditLog]:

    query = select(AuditLog)

    if entity_type:
        query = query.where(
            AuditLog.entity_type == entity_type
        )

    if entity_id is not None:
        query = query.where(
            AuditLog.entity_id == entity_id
        )

    if action:
        query = query.where(
            AuditLog.action == action
        )

    if performed_by:
        query = query.where(
            AuditLog.performed_by.icontains(
                performed_by,
                autoescape=True
            )
        )

    query = (
        query
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(query).all())


# GET AUDIT LOG BY ID
def get_audit_log(
    db: Session,
    log_id: int
) -> AuditLog:

    audit_log = db.get(AuditLog, log_id)

    if audit_log is None:
        raise HTTPException(
            status_code=404,
            detail="Audit log not found"
        )

    return audit_log