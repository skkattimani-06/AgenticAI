"""
ORM models.

Tables:
- User            : authenticated Google account + encrypted OAuth tokens
- Email           : ingested emails with agent-derived metadata
- AgentAction     : audit log of every action an agent proposed/executed
- Reminder        : scheduled reminders derived from emails
- CalendarEvent   : meetings created/detected by the Calendar Agent
- UserPreference  : long-term memory the Memory Agent maintains
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Priority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class IntentCategory(str, enum.Enum):
    INTERNSHIP = "internship"
    INTERVIEW = "interview"
    COLLEGE = "college"
    MEETING = "meeting"
    ASSIGNMENT = "assignment"
    PERSONAL = "personal"
    FINANCE = "finance"
    SHOPPING = "shopping"
    TRAVEL = "travel"
    SPAM = "spam"
    SOCIAL = "social"
    PROMOTION = "promotion"
    NEWSLETTER = "newsletter"
    EMERGENCY = "emergency"
    OTHER = "other"


class ActionStatus(str, enum.Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    encrypted_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    emails: Mapped[list["Email"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    preferences: Mapped[list["UserPreference"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class Email(Base):
    __tablename__ = "emails"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)

    gmail_message_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    thread_id: Mapped[str] = mapped_column(String(255), index=True)

    sender: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(998))
    body: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attachments: Mapped[list | None] = mapped_column(JSON, nullable=True)

    intent: Mapped[IntentCategory | None] = mapped_column(Enum(IntentCategory), nullable=True)
    priority: Mapped[Priority | None] = mapped_column(Enum(Priority), nullable=True)
    is_spam: Mapped[bool] = mapped_column(default=False)
    sentiment: Mapped[str | None] = mapped_column(String(50), nullable=True)

    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_reply: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    owner: Mapped["User"] = relationship(back_populates="emails")
    actions: Mapped[list["AgentAction"]] = relationship(back_populates="email", cascade="all, delete-orphan")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="email", cascade="all, delete-orphan")


class AgentAction(Base):
    """Audit trail: every action an agent proposes, and whether the user approved it."""

    __tablename__ = "agent_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email_id: Mapped[str | None] = mapped_column(ForeignKey("emails.id"), nullable=True, index=True)

    agent_name: Mapped[str] = mapped_column(String(100))
    action_type: Mapped[str] = mapped_column(String(100))  # e.g. "send_reply", "create_event"
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[ActionStatus] = mapped_column(Enum(ActionStatus), default=ActionStatus.PROPOSED)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    email: Mapped["Email | None"] = relationship(back_populates="actions")


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email_id: Mapped[str | None] = mapped_column(ForeignKey("emails.id"), nullable=True, index=True)

    title: Mapped[str] = mapped_column(String(255))
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_sent: Mapped[bool] = mapped_column(default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    email: Mapped["Email | None"] = relationship(back_populates="reminders")


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    email_id: Mapped[str | None] = mapped_column(ForeignKey("emails.id"), nullable=True)

    google_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    participants: Mapped[list | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserPreference(Base):
    """Long-term memory: key/value preferences learned about the user."""

    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)

    key: Mapped[str] = mapped_column(String(100))  # e.g. "reply_tone", "working_hours"
    value: Mapped[dict] = mapped_column(JSON)

    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    owner: Mapped["User"] = relationship(back_populates="preferences")
