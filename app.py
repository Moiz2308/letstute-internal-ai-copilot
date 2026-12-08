import streamlit as st

# 1. MUST BE THE VERY FIRST STREAMLIT CALL
st.set_page_config(
    page_title="LetsTute AI Copilot",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

import os
import sys

# Workaround for ChromaDB SQLite on Linux (Streamlit Cloud)
try:
    __import__('pysqlite3')
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')
except ImportError:
    pass

import pandas as pd
from dotenv import load_dotenv

# Silence Chroma telemetry
os.environ["ANONYMIZED_TELEMETRY"] = "False"

from src.db import (
    init_db,
    authenticate_user,
    get_chat_history,
    get_all_tickets,
    get_recent_logs
)
from src.agent import run_agent

# Initialize database schema and seeds
init_db()

# Custom CSS styling
st.markdown("""
<style>
    .reportview-container { margin-top: -2em; }
    .stDeployButton { display: none; }
    footer { visibility: hidden; }
    .badge-admin {
        background-color: #ff4b4b; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 0.8em;
    }
    .badge-emp {
        background-color: #0068c9; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 0.8em;
    }
</style>
""", unsafe_allow_html=True)

# Authentication State
if "user" not in st.session_state:
    st.session_state["user"] = None


def login_screen():
    st.markdown("<h2 style='text-align: center;'>🎓 LetsTute Internal AI Copilot</h2>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: gray;'>Enterprise Knowledge Assistant with Role-Based Access Control</p>", unsafe_allow_html=True)
    st.divider()

    col1, col2, col3 = st.columns([1, 1.2, 1])

    with col2:
        st.subheader("Sign In")
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        login_btn = st.button("Login", use_container_width=True, type="primary")

        if login_btn:
            user = authenticate_user(username.strip(), password.strip())
            if user:
                st.session_state["user"] = user
                st.success(f"Welcome, {user['full_name']}!")
                st.rerun()
            else:
                st.error("Invalid username or password.")

        st.markdown("---")
        st.markdown("##### 🔑 Demo Credentials (Click to test):")
        st.info("""
        **Employee Access:**
        - Username: `emp_rahul` | Password: `letstute123`
        - *Access:* HR policies & course guidelines only.

        **Admin Access:**
        - Username: `admin_sneha` | Password: `admin123`
        - *Access:* Full company docs, strategic finance & audit logs.
        """)


def main_dashboard():
    user = st.session_state["user"]

    # Sidebar
    with st.sidebar:
        st.markdown("### 🎓 LetsTute Copilot")
        st.markdown(f"**User:** {user['full_name']}")
        role_class = "badge-admin" if user["role"] == "admin" else "badge-emp"
        st.markdown(f"**Role:** <span class='{role_class}'>{user['role'].upper()}</span>", unsafe_allow_html=True)
        st.markdown(f"**Username:** `{user['username']}`")
        st.divider()

        st.markdown("#### 💡 Quick Test Queries")
        q1 = st.button("📋 Hybrid & Leave Policy")
        q2 = st.button("🔒 Q1 Revenue Target (RBAC test)")
        q3 = st.button("🛠️ Raise LMS Support Ticket")

        st.divider()
        if st.button("Sign Out", use_container_width=True):
            st.session_state["user"] = None
            st.rerun()

    # Tabs
    if user["role"] == "admin":
        tab_chat, tab_tickets, tab_logs = st.tabs(["💬 AI Assistant", "🎫 Support Tickets", "📊 Admin Observability"])
    else:
        tab_chat, tab_tickets = st.tabs(["💬 AI Assistant", "🎫 Support Tickets"])

    # Tab 1: Chat Assistant
    with tab_chat:
        st.caption(f"Logged in as **{user['full_name']}** ({user['role'].capitalize()}). Inquiries governed by RBAC.")

        # Chat history
        history = get_chat_history(user["username"], limit=30)
        for msg in history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("sources"):
                    st.caption(f"📚 **Sources Cited:** `{msg['sources']}`")

        # Quick query buttons
        quick_query = None
        if q1:
            quick_query = "What is our hybrid work and remote work policy?"
        elif q2:
            quick_query = "What are our Q1 2025 revenue targets?"
        elif q3:
            quick_query = "My LMS video upload is failing with error 500. Please raise an urgent support ticket."

        user_input = st.chat_input("Ask a question about LetsTute policies or ask to raise a ticket...")
        query_to_run = quick_query if quick_query else user_input

        if query_to_run:
            with st.chat_message("user"):
                st.markdown(query_to_run)

            with st.chat_message("assistant"):
                with st.spinner("Analyzing knowledge base & executing actions..."):
                    result = run_agent(
                        username=user["username"],
                        user_role=user["role"],
                        user_full_name=user["full_name"],
                        user_query=query_to_run
                    )

                st.markdown(result["answer"])

                if result["sources"]:
                    st.caption(f"📚 **Sources Cited:** `{', '.join(result['sources'])}`")

                if result["tool_called"]:
                    st.success(f"⚙️ **Tool Executed:** `{result['tool_called']}` (Action logged to database)")

                st.caption(f"⏱️ Response latency: {result['latency']}s")

            st.rerun()

    # Tab 2: Tickets
    with tab_tickets:
        st.subheader("Registered Support Tickets")
        st.caption("Tickets created via the AI Copilot's function-calling tool.")
        tickets = get_all_tickets()
        if tickets:
            df_tickets = pd.DataFrame(tickets)
            if user["role"] == "employee":
                df_tickets = df_tickets[df_tickets["username"] == user["username"]]

            st.dataframe(
                df_tickets[["ticket_id", "username", "title", "priority", "status", "created_at"]],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No tickets created yet.")

    # Tab 3: Admin Observability
    if user["role"] == "admin":
        with tab_logs:
            st.subheader("System Observability & Audit Logs")
            st.caption("Real-time logging of user queries, tools triggered, latencies, and security events.")
            logs = get_recent_logs(limit=50)
            if logs:
                df_logs = pd.DataFrame(logs)
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Queries Logged", len(df_logs))
                col2.metric("Avg Latency", f"{round(df_logs['latency_seconds'].mean(), 2)}s")
                tools_used_count = df_logs['tool_called'].dropna().count()
                col3.metric("Tool Invocations", int(tools_used_count))

                st.dataframe(
                    df_logs[["id", "username", "user_role", "query", "tool_called", "latency_seconds", "status", "timestamp"]],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("No audit logs available yet.")


if st.session_state["user"] is None:
    login_screen()
else:
    main_dashboard()
