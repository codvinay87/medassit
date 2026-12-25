from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.alerts import list_alerts_for_dashboard
from app.shared.deps import require_roles

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def list_alerts(
    status: str = Query(default="NEW,CALL_NOW"),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("medical_support", "admin")),
):
    statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
    return {"items": list_alerts_for_dashboard(db, statuses)}