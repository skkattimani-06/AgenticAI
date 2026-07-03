"""Google Tasks API service — used by the Reminder Agent to create reminders."""

from datetime import datetime
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.logging import logger
from app.utils.exceptions import TasksAPIError


class TasksService:
    def __init__(self, credentials: Credentials) -> None:
        self._service = build("tasks", "v1", credentials=credentials, cache_discovery=False)

    def create_task(self, title: str, due: datetime, notes: str | None = None, tasklist_id: str = "@default") -> dict[str, Any]:
        body: dict[str, Any] = {"title": title, "due": due.isoformat()}
        if notes:
            body["notes"] = notes
        try:
            return self._service.tasks().insert(tasklist=tasklist_id, body=body).execute()
        except HttpError as exc:
            logger.error(f"Tasks create_task failed: {exc}")
            raise TasksAPIError(str(exc)) from exc
