"""Calendar routes: manual meeting creation and conflict checking."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_calendar_service, get_current_user
from app.db.models import User
from app.services.calendar_service import CalendarService

router = APIRouter(prefix="/calendar", tags=["calendar"])


class CreateEventRequest(BaseModel):
    title: str
    start_time: datetime
    duration_minutes: int = 30
    location: str | None = None
    participants: list[str] = []


@router.post("/events")
async def create_event(
    request: CreateEventRequest,
    user: User = Depends(get_current_user),
    calendar: CalendarService = Depends(get_calendar_service),
):
    end_time = request.start_time + timedelta(minutes=request.duration_minutes)
    conflicts = calendar.find_conflicts(request.start_time, end_time)

    if conflicts:
        alternative = calendar.suggest_alternative_slot(request.start_time, request.duration_minutes)
        return {"created": False, "conflict": True, "suggested_alternative": alternative}

    event = calendar.create_event(
        title=request.title,
        start_time=request.start_time,
        end_time=end_time,
        location=request.location,
        participants=request.participants,
    )
    return {"created": True, "event": event}
