"""
Gmail API service.

Wraps google-api-python-client so agents never talk to the raw API directly.
All methods expect a valid OAuth2 `Credentials` object obtained via
app.services.auth_service (or reconstructed from stored encrypted tokens).
"""

from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.logging import logger
from app.schemas.email import Attachment, RawEmail
from app.utils.exceptions import GmailAPIError
from app.utils.helpers import decode_base64url, safe_get, strip_html


class GmailService:
    def __init__(self, credentials: Credentials) -> None:
        self._service = build("gmail", "v1", credentials=credentials, cache_discovery=False)

    def list_unread_message_ids(self, max_results: int = 25) -> list[str]:
        try:
            resp = (
                self._service.users()
                .messages()
                .list(userId="me", q="is:unread", maxResults=max_results)
                .execute()
            )
            return [m["id"] for m in resp.get("messages", [])]
        except HttpError as exc:
            logger.error(f"Gmail list_unread failed: {exc}")
            raise GmailAPIError(str(exc)) from exc

    def fetch_message(self, message_id: str) -> RawEmail:
        try:
            msg = (
                self._service.users()
                .messages()
                .get(userId="me", id=message_id, format="full")
                .execute()
            )
        except HttpError as exc:
            logger.error(f"Gmail fetch_message failed for {message_id}: {exc}")
            raise GmailAPIError(str(exc)) from exc

        headers = {h["name"].lower(): h["value"] for h in safe_get(msg, "payload", "headers", default=[])}
        body = self._extract_body(msg["payload"])
        attachments = self._extract_attachments(msg["payload"])

        return RawEmail(
            gmail_message_id=msg["id"],
            thread_id=msg["threadId"],
            sender=headers.get("from", "unknown"),
            subject=headers.get("subject", "(no subject)"),
            body=strip_html(body),
            received_at=self._parse_internal_date(msg.get("internalDate")),
            attachments=attachments,
        )

    def send_message(self, raw_mime_message_b64: str, thread_id: str | None = None) -> dict[str, Any]:
        """Send a pre-encoded RFC 2822 MIME message (base64url). Requires explicit user approval upstream."""
        body: dict[str, Any] = {"raw": raw_mime_message_b64}
        if thread_id:
            body["threadId"] = thread_id
        try:
            return self._service.users().messages().send(userId="me", body=body).execute()
        except HttpError as exc:
            logger.error(f"Gmail send_message failed: {exc}")
            raise GmailAPIError(str(exc)) from exc

    def create_draft(self, raw_mime_message_b64: str, thread_id: str | None = None) -> dict[str, Any]:
        message: dict[str, Any] = {"raw": raw_mime_message_b64}
        if thread_id:
            message["threadId"] = thread_id
        try:
            return (
                self._service.users()
                .drafts()
                .create(userId="me", body={"message": message})
                .execute()
            )
        except HttpError as exc:
            logger.error(f"Gmail create_draft failed: {exc}")
            raise GmailAPIError(str(exc)) from exc

    @staticmethod
    def _extract_body(payload: dict[str, Any]) -> str:
        if "parts" in payload:
            for part in payload["parts"]:
                if part.get("mimeType") == "text/plain" and safe_get(part, "body", "data"):
                    return decode_base64url(part["body"]["data"])
            for part in payload["parts"]:
                if part.get("mimeType") == "text/html" and safe_get(part, "body", "data"):
                    return decode_base64url(part["body"]["data"])
        data = safe_get(payload, "body", "data")
        return decode_base64url(data) if data else ""

    @staticmethod
    def _extract_attachments(payload: dict[str, Any]) -> list[Attachment]:
        attachments: list[Attachment] = []
        for part in payload.get("parts", []) or []:
            filename = part.get("filename")
            if filename:
                attachments.append(
                    Attachment(
                        filename=filename,
                        mime_type=part.get("mimeType", "application/octet-stream"),
                        size_bytes=safe_get(part, "body", "size", default=0),
                    )
                )
        return attachments

    @staticmethod
    def _parse_internal_date(internal_date_ms: str | None):
        from datetime import datetime, timezone

        if not internal_date_ms:
            return datetime.now(timezone.utc)
        return datetime.fromtimestamp(int(internal_date_ms) / 1000, tz=timezone.utc)
