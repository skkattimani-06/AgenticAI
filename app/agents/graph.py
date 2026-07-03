"""
LangGraph pipeline definition.

Wires the individual agents into a directed graph matching the architecture:

  Email Reader -> Intent Classifier -> Spam Detection -> Priority
    -> Sentiment -> Notification (summary) -> Reply Generator
    -> Calendar -> Reminder -> Memory (persist)

Spam emails short-circuit after Spam Detection (no reply/calendar/reminder
agents run on spam).
"""

from langgraph.graph import END, StateGraph

from app.agents.base_agent import AgentState
from app.agents.calendar_agent import CalendarAgent
from app.agents.email_reader_agent import EmailReaderAgent
from app.agents.intent_classifier_agent import IntentClassifierAgent
from app.agents.memory_agent import MemoryAgent
from app.agents.notification_agent import NotificationAgent
from app.agents.priority_agent import PriorityAgent
from app.agents.reminder_agent import ReminderAgent
from app.agents.reply_generator_agent import ReplyGeneratorAgent
from app.agents.sentiment_agent import SentimentAgent
from app.agents.spam_detection_agent import SpamDetectionAgent


def _route_after_spam_check(state: AgentState) -> str:
    """Skip the rest of the pipeline for spam — save LLM calls and avoid drafting replies to junk."""
    if state.get("spam", {}).get("is_spam"):
        return "memory"
    return "priority"


def build_email_pipeline(
    email_reader: EmailReaderAgent,
    intent_classifier: IntentClassifierAgent,
    spam_detector: SpamDetectionAgent,
    priority_agent: PriorityAgent,
    sentiment_agent: SentimentAgent,
    notification_agent: NotificationAgent,
    reply_generator: ReplyGeneratorAgent,
    calendar_agent: CalendarAgent,
    reminder_agent: ReminderAgent,
    memory_agent: MemoryAgent,
):
    """Compile and return the LangGraph pipeline. Call once at startup and reuse."""
    graph = StateGraph(AgentState)

    graph.add_node("read_email", email_reader.run)
    graph.add_node("classify_intent", intent_classifier.run)
    graph.add_node("detect_spam", spam_detector.run)
    graph.add_node("priority", priority_agent.run)
    graph.add_node("sentiment", sentiment_agent.run)
    graph.add_node("summarize", notification_agent.run)
    graph.add_node("draft_reply", reply_generator.run)
    graph.add_node("calendar", calendar_agent.run)
    graph.add_node("reminders", reminder_agent.run)
    graph.add_node("memory", memory_agent.run)

    graph.set_entry_point("read_email")
    graph.add_edge("read_email", "classify_intent")
    graph.add_edge("classify_intent", "detect_spam")
    graph.add_conditional_edges("detect_spam", _route_after_spam_check, {"priority": "priority", "memory": "memory"})
    graph.add_edge("priority", "sentiment")
    graph.add_edge("sentiment", "summarize")
    graph.add_edge("summarize", "draft_reply")
    graph.add_edge("draft_reply", "calendar")
    graph.add_edge("calendar", "reminders")
    graph.add_edge("reminders", "memory")
    graph.add_edge("memory", END)

    return graph.compile()
