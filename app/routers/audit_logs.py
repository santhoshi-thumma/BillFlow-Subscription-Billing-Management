
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Path
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import require_admin
from app.schemas import AuditLogResponse
from app.services import audit_service


router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Logs"]
)


# ============================================================
# LIST AND FILTER AUDIT LOGS
# ============================================================

@router.get(
    "",
    response_model=list[AuditLogResponse],
    summary="Retrieve and filter audit logs",
    description=(
        "Retrieve audit records with optional customer, "
        "entity, action, actor and UTC date-range filters. "
        "Administrator access is required."
    )
)
def list_audit_logs(

    entity_type: str | None = Query(
        default=None,
        max_length=50,
        description="Type of affected entity"
    ),

    entity_id: int | None = Query(
        default=None,
        gt=0,
        description="ID of the affected entity"
    ),

    action: str | None = Query(
        default=None,
        max_length=50,
        description="Audit action to filter"
    ),

    performed_by: str | None = Query(
        default=None,
        max_length=255,
        description="Administrator or system actor"
    ),

    customer_id: int | None = Query(
        default=None,
        gt=0,
        description="Retrieve activities for a specific customer"
    ),

    from_date: date | None = Query(
        default=None,
        description="Starting date in UTC, inclusive"
    ),

    to_date: date | None = Query(
        default=None,
        description="Ending date in UTC, inclusive"
    ),

    skip: int = Query(
        default=0,
        ge=0,
        description="Number of records to skip"
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
        description="Maximum number of records to return"
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin)

) -> list[AuditLogResponse]:

    return audit_service.list_audit_logs(
        db=db,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        performed_by=performed_by,
        customer_id=customer_id,
        from_date=from_date,
        to_date=to_date,
        skip=skip,
        limit=limit
    )


# ============================================================
# GET INDIVIDUAL AUDIT LOG
# ============================================================

@router.get(
    "/{log_id}",
    response_model=AuditLogResponse,
    summary="Retrieve audit log by ID",
    description=(
        "Retrieve an individual audit record, including "
        "historical values and activity information."
    )
)
def get_audit_log(

    log_id: int = Path(
        gt=0,
        description="Unique audit record ID"
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin)

) -> AuditLogResponse:

    return audit_service.get_audit_log(
        db=db,
        log_id=log_id
    )
