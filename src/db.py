import sqlite3
import hashlib
from datetime import datetime
from typing import List, Dict, Optional

DB_PATH = "internal_assistant.db"

def get_connection():
    """Returns a SQLite connection with dictionary-like row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database schema and seeds default users."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('employee', 'admin'))
        )
    """)

    # 2. Chat History Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            sources TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (username) REFERENCES users (username)
        )
    """)

    # 3. Support Tickets Table (For Tool/Function Calling)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS support_tickets (
            ticket_id TEXT PRIMARY KEY,
            username TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT DEFAULT 'OPEN',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (username) REFERENCES users (username)
        )
    """)

    # 4. Audit & Performance Logs Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            user_role TEXT NOT NULL,
            query TEXT NOT NULL,
            tool_called TEXT,
            latency_seconds REAL,
            status TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Seed Default Users if empty (passwords hashed with SHA-256)
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        seed_users = [
            ("emp_rahul", hashlib.sha256("letstute123".encode()).hexdigest(), "Rahul Verma", "employee"),
            ("admin_sneha", hashlib.sha256("admin123".encode()).hexdigest(), "Sneha Kulkarni", "admin")
        ]
        cursor.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", seed_users)

    conn.commit()
    conn.close()

def authenticate_user(username: str, password_plain: str) -> Optional[Dict]:
    """Authenticates credentials against SQLite."""
    conn = get_connection()
    cursor = conn.cursor()
    pwd_hash = hashlib.sha256(password_plain.encode()).hexdigest()
    cursor.execute("SELECT username, full_name, role FROM users WHERE username = ? AND password_hash = ?", (username, pwd_hash))
    user = cursor.fetchone()
    conn.close()
    if user:
        return dict(user)
    return None

def save_chat_message(username: str, role: str, content: str, sources: str = ""):
    """Persists a single message in the chat history."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_history (username, role, content, sources) VALUES (?, ?, ?, ?)",
        (username, role, content, sources)
    )
    conn.commit()
    conn.close()

def get_chat_history(username: str, limit: int = 50) -> List[Dict]:
    """Retrieves conversation history for a specific user."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT role, content, sources, timestamp FROM chat_history WHERE username = ? ORDER BY id ASC LIMIT ?",
        (username, limit)
    )
    messages = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return messages

def create_ticket_record(ticket_id: str, username: str, title: str, description: str, priority: str = "Medium"):
    """Inserts a new ticket created via tool-calling."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO support_tickets (ticket_id, username, title, description, priority) VALUES (?, ?, ?, ?, ?)",
        (ticket_id, username, title, description, priority)
    )
    conn.commit()
    conn.close()

def log_audit(username: str, user_role: str, query: str, tool_called: Optional[str], latency: float, status: str):
    """Logs system metrics and queries for observability."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (username, user_role, query, tool_called, latency_seconds, status) VALUES (?, ?, ?, ?, ?, ?)",
        (username, user_role, query, tool_called, latency, status)
    )
    conn.commit()
    conn.close()

def get_all_tickets() -> List[Dict]:
    """Returns all support tickets (for Admin review)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM support_tickets ORDER BY created_at DESC")
    tickets = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tickets

def get_recent_logs(limit: int = 25) -> List[Dict]:
    """Returns recent audit logs (for Admin observability tab)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?", (limit,))
    logs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return logs