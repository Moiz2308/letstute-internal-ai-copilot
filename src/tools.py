import os
import random
import requests
from typing import Dict, Any
from dotenv import load_dotenv
from src.db import create_ticket_record

load_dotenv()

def execute_create_support_ticket(username: str, title: str, description: str, priority: str = "Medium") -> Dict[str, Any]:
    """
    Executes support ticket creation:
    1. Saves ticket into SQLite database.
    2. Sends HTTP POST request to external webhook (if configured) for automation.
    """
    ticket_id = f"TICK-{random.randint(1000, 9999)}"
    
    # 1. Save to SQLite
    try:
        create_ticket_record(
            ticket_id=ticket_id,
            username=username,
            title=title,
            description=description,
            priority=priority
        )
        db_status = "Saved to internal database"
    except Exception as e:
        db_status = f"Database error: {str(e)}"

    # 2. Fire REST API Webhook (simulating external Jira / Slack / n8n notification)
    webhook_url = os.getenv("WEBHOOK_URL", "").strip()
    webhook_status = "No webhook configured (skipped)"

    if webhook_url:
        payload = {
            "event": "ticket_created",
            "ticket_id": ticket_id,
            "created_by": username,
            "title": title,
            "description": description,
            "priority": priority
        }
        try:
            resp = requests.post(webhook_url, json=payload, timeout=5)
            webhook_status = f"Webhook fired successfully (HTTP {resp.status_code})"
        except Exception as err:
            webhook_status = f"Webhook delivery failed: {str(err)}"

    return {
        "status": "success",
        "ticket_id": ticket_id,
        "title": title,
        "priority": priority,
        "db_status": db_status,
        "webhook_status": webhook_status,
        "message": f"Support ticket {ticket_id} has been registered with {priority} priority."
    }


# Tool Definitions in OpenAI / Groq standard JSON Schema format
AVAILABLE_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "create_support_ticket",
            "description": "Create an internal IT, HR, or operational support ticket when a user reports an issue, bug, or request.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "A short, descriptive title of the issue."
                    },
                    "description": {
                        "type": "string",
                        "description": "Full details of the issue or request reported by the user."
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["Low", "Medium", "High", "Critical"],
                        "description": "Priority level based on urgency. Defaults to Medium."
                    }
                },
                "required": ["title", "description"]
            }
        }
    }
]