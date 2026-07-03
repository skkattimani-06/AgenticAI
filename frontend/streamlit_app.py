"""
Streamlit MVP frontend for the AI Email Assistant.

A lightweight dashboard consuming the FastAPI backend. Run with:
    streamlit run frontend/streamlit_app.py

Assumes the user has already authenticated via the backend's OAuth flow
(session_token cookie set in the same browser session).
"""

import os

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

st.set_page_config(page_title="AI Email Assistant", page_icon="📬", layout="wide")

st.title("📬 AI Email Assistant")
st.caption("Autonomous multi-agent inbox management")

with st.sidebar:
    st.header("Actions")
    if st.button("🔄 Sync Unread Emails"):
        with st.spinner("Running agent pipeline on unread emails..."):
            resp = requests.post(f"{API_BASE_URL}/emails/sync")
            if resp.ok:
                st.success(f"Processed {resp.json()['processed_count']} emails")
            else:
                st.error(f"Sync failed: {resp.text}")

    st.divider()
    dark_mode = st.toggle("Dark Mode", value=False)

tab_dashboard, tab_inbox, tab_actions, tab_calendar = st.tabs(
    ["📊 Dashboard", "📥 Inbox", "🤖 AI Suggestions", "📅 Calendar"]
)

with tab_dashboard:
    st.subheader("Inbox Summary (last 24h)")
    resp = requests.get(f"{API_BASE_URL}/dashboard/summary")
    if resp.ok:
        summary = resp.json()
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Emails", summary["total_emails"])
        col2.metric("Urgent", summary["urgent_count"])
        col3.metric("High Priority", summary["high_priority_count"])
        st.info(summary["headline"])
        st.bar_chart(summary["categories"])
    else:
        st.warning("Could not load summary. Have you logged in and synced your inbox?")

    st.subheader("Daily Briefing")
    briefing_resp = requests.get(f"{API_BASE_URL}/dashboard/briefing")
    if briefing_resp.ok:
        briefing = briefing_resp.json()
        st.write(briefing["narrative"])
        st.write("**Important emails today:**")
        for e in briefing["important_emails"]:
            st.write(f"- [{e['priority']}] {e['subject']}")
        st.write("**Deadlines today:**")
        for d in briefing["deadlines_today"]:
            st.write(f"- {d['title']} — due {d['remind_at']}")

with tab_inbox:
    st.subheader("Processed Emails")
    resp = requests.get(f"{API_BASE_URL}/emails/")
    if resp.ok:
        emails = resp.json()
        for e in emails:
            with st.expander(f"[{e.get('priority', 'n/a')}] {e['subject']} — {e['sender']}"):
                st.write(f"**Intent:** {e.get('intent')}")
                st.write(f"**Sentiment:** {e.get('sentiment')}")
                st.write(f"**Spam:** {e.get('is_spam')}")
                st.write(f"**Summary:** {e.get('summary')}")
    else:
        st.warning("No emails found. Try syncing first.")

with tab_actions:
    st.subheader("Pending AI Suggestions")
    resp = requests.get(f"{API_BASE_URL}/agents/actions/")
    if resp.ok:
        actions = resp.json()
        if not actions:
            st.write("No pending actions. You're all caught up! ✅")
        for action in actions:
            with st.expander(f"{action['action_type']} — via {action['agent_name']}"):
                st.json(action["payload"])
                col_approve, col_reject = st.columns(2)
                if col_approve.button("✅ Approve", key=f"approve_{action['id']}"):
                    r = requests.post(f"{API_BASE_URL}/agents/actions/{action['id']}/approve")
                    st.success("Approved and executed!") if r.ok else st.error(r.text)
                if col_reject.button("❌ Reject", key=f"reject_{action['id']}"):
                    r = requests.post(f"{API_BASE_URL}/agents/actions/{action['id']}/reject")
                    st.info("Rejected.") if r.ok else st.error(r.text)
    else:
        st.warning("Could not load pending actions.")

with tab_calendar:
    st.subheader("Schedule a Meeting Manually")
    with st.form("create_event_form"):
        title = st.text_input("Title")
        start_date = st.date_input("Date")
        start_time = st.time_input("Time")
        duration = st.number_input("Duration (minutes)", value=30, step=15)
        location = st.text_input("Location (optional)")
        submitted = st.form_submit_button("Create Event")

        if submitted:
            import datetime as dt

            start_dt = dt.datetime.combine(start_date, start_time).isoformat()
            payload = {
                "title": title,
                "start_time": start_dt,
                "duration_minutes": duration,
                "location": location or None,
                "participants": [],
            }
            r = requests.post(f"{API_BASE_URL}/calendar/events", json=payload)
            if r.ok:
                result = r.json()
                if result.get("conflict"):
                    st.warning(f"Conflict detected. Suggested alternative: {result['suggested_alternative']}")
                else:
                    st.success("Event created!")
            else:
                st.error(r.text)
