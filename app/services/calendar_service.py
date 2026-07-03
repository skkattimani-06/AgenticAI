"""
Google Calendar API service.

Handles conflict detection and event creation. The Calendar Agent uses this
service after extracting meeting details from an email via the LLM.
"""

from datetime import datetime, timedelta
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.logging import logger
from app.utils.exceptions import CalendarAPIError


class CalendarService:
    def __init__(self, credentials: Credentials) -> None:
        self._service = build("calendar", "v3", credentials=credentials, cache_discovery=False)

    def find_conflicts(self, start_time: datetime, end_time: datetime, calendar_id: str = "primary") -> list[dict[str, Any]]:
        try:
            resp = (
                self._service.events()
                .list(
                    calendarId=calendar_id,
                    timeMin=start_time.isoformat(),
                    timeMax=end_time.isoformat(),
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            return resp.get("items", [])
        except HttpError as exc:
            logger.error(f"Calendar find_conflicts failed: {exc}")
            raise CalendarAPIError(str(exc)) from exc

    def suggest_alternative_slot(
        self, start_time: datetime, duration_minutes: int, calendar_id: str = "primary", max_tries: int = 8
    ) -> datetime:
        """Naively walk forward in 30-minute increments until a free slot is found."""
        candidate = start_time
        for _ in range(max_tries):
            candidate_end = candidate + timedelta(minutes=duration_minutes)
            if not self.find_conflicts(candidate, candidate_end, calendar_id):
                return candidate
            candidate += timedelta(minutes=30)
        return candidate  # fall back to last tried slot even if still conflicting

    def create_event(
        self,
        title: str,
        start_time: datetime,
        end_time: datetime,
        location: str | None = None,
        participants: list[str] | None = None,
        calendar_id: str = "primary",
    ) -> dict[str, Any]:
        event_body: dict[str, Any] = {
            "summary": title,
            "start": {"dateTime": start_time.isoformat()},
            "end": {"dateTime": end_time.isoformat()},
        }
        if location:
            event_body["location"] = location
        if participants:
            event_body["attendees"] = [{"email": p} for p in participants]

        try:
            return (
                self._service.events()
                .insert(calendarId=calendar_id, body=event_body, sendUpdates="all")
                .execute()
            )
        except HttpError as exc:
            logger.error(f"Calendar create_event failed: {exc}")
            raise CalendarAPIError(str(exc)) from exc
