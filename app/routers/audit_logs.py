from fastapi import (
    APIRouter,
    Depends,
    Query,
    Path
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user
from app.schemas import AuditLogResponse
from app.services import audit_service


router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Logs"]
)


# LIST AUDIT LOGS
@router.get(
    "",
    response_model=list[AuditLogResponse],
    summary="Retrieve and filter audit logs"
)
def list_audit_logs(
    entity_type: str | None = Query(
        default=None,
        max_length=50
    ),
    entity_id: int | None = Query(
        default=None,
        gt=0
    ),
    action: str | None = Query(
        default=None,
        max_length=50
    ),
    performed_by: str | None = Query(
        default=None,
        max_length=255
    ),
    skip: int = Query(
        default=0,
        ge=0
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return audit_service.list_audit_logs(
        db=db,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        performed_by=performed_by,
        skip=skip,
        limit=limit
    )


# GET AUDIT LOG BY ID
@router.get(
    "/{log_id}",
    response_model=AuditLogResponse,
    summary="Retrieve audit log by ID"
)
def get_audit_log(
    log_id: int = Path(gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return audit_service.get_audit_log(
        db=db,
        log_id=log_id
    )