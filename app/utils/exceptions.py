"""Custom exception hierarchy for consistent error handling across the app."""


class AppError(Exception):
    """Base class for all application-specific errors."""


class LLMError(AppError):
    """Raised when the LLM provider fails or returns malformed output."""


class GmailAPIError(AppError):
    """Raised when a Gmail API call fails."""


class CalendarAPIError(AppError):
    """Raised when a Google Calendar API call fails."""


class TasksAPIError(AppError):
    """Raised when a Google Tasks API call fails."""


class AuthError(AppError):
    """Raised on OAuth / authentication failures."""


class AgentError(AppError):
    """Raised when an agent fails to complete its step in the pipeline."""
