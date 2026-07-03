"""Pydantic schemas — the data contracts passed between agents and the API layer."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ActionStatus, IntentCategory, Priority


class Attachment(BaseModel):
    filename: str
    mime_type: str
    size_bytes: int


class RawEmail(BaseModel):
    """Output of the Email Reader Agent — the raw, parsed email."""

    gmail_message_id: str
    thread_id: str
    sender: str
    subject: str
    body: str
    received_at: datetime
    attachments: list[Attachment] = Field(default_factory=list)


class IntentResult(BaseModel):
    category: IntentCategory
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


class PriorityResult(BaseModel):
    level: Priority
    reasoning: str
    detected_deadline: datetime | None = None


class SpamResult(BaseModel):
    is_spam: bool
    confidence: float = Field(ge=0.0, le=1.0)


class SentimentResult(BaseModel):
    sentiment: str  # happy | angry | frustrated | urgent | excited | neutral
    confidence: float = Field(ge=0.0, le=1.0)


class ReplyDraft(BaseModel):
    tone: str  # formal | friendly | short | detailed | professional
    subject: str
    body: str


class MeetingDetails(BaseModel):
    title: str
    start_time: datetime
    end_time: datetime
    location: str | None = None
    participants: list[str] = Field(default_factory=list)
    has_conflict: bool = False
    suggested_alternative: datetime | None = None


class ReminderDraft(BaseModel):
    title: str
    remind_at: datetime


class EmailAnalysis(BaseModel):
    """The fully-enriched email after passing through the agent pipeline."""

    model_config = ConfigDict(from_attributes=True)

    raw: RawEmail
    intent: IntentResult
    priority: PriorityResult
    spam: SpamResult
    sentiment: SentimentResult | None = None
    summary: str
    suggested_reply: ReplyDraft | None = None
    meeting: MeetingDetails | None = None
    reminders: list[ReminderDraft] = Field(default_factory=list)


class AgentActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_name: str
    action_type: str
    payload: dict[str, Any]
    status: ActionStatus
    result: dict[str, Any] | None = None


class ApproveActionRequest(BaseModel):
    action_id: str
    approve: bool


class InboxSummary(BaseModel):
    total_emails: int
    urgent_count: int
    high_priority_count: int
    categories: dict[str, int]
    headline: str


class DailyBriefing(BaseModel):
    date: datetime
    meetings_today: list[MeetingDetails]
    deadlines_today: list[ReminderDraft]
    unread_important: list[EmailAnalysis]
    narrative: str
