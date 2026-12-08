import os
import json
import time
from typing import Dict, Any, List, Tuple
from dotenv import load_dotenv
from groq import Groq

from src.rag import retrieve_context
from src.tools import AVAILABLE_TOOLS_SCHEMA, execute_create_support_ticket
from src.db import save_chat_message, log_audit, get_chat_history

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL_NAME = "openai/gpt-oss-20b"


def build_system_prompt(role: str, user_name: str, context: str) -> str:
    """Builds a role-aware system prompt with strict guardrails."""
    return f"""You are the LetsTute Internal AI Copilot, a secure enterprise assistant for Universal Learning Aid Pvt. Ltd. (LetsTute).

CURRENT USER:
- Name: {user_name}
- Role: {role.upper()}

RETRIEVED COMPANY KNOWLEDGE BASE CONTEXT:
\"\"\"
{context if context else "No relevant company documents were found for this query."}
\"\"\"

STRICT OPERATING INSTRUCTIONS:
1. Grounding & Anti-Hallucination: Answer questions about company policies, courses, operations, or finances STRICTLY based on the provided RETRIEVED CONTEXT above.
2. Fallback: If the answer cannot be found in the context and it is NOT a request to perform an action (like creating a ticket), explicitly reply: "I do not have access to this information in the available company documentation." Do NOT invent or assume internal policies.
3. Citations: Whenever you use information from the context, always cite the source filename at the end of your response (e.g., "Source: hr_policies.md").
4. Action/Tool Requests: If the user reports an IT problem, HR complaint, or bug, or asks to raise a ticket, you MUST call the `create_support_ticket` tool.
5. Professional Tone: Maintain a concise, helpful, enterprise-appropriate tone.
"""


def run_agent(username: str, user_role: str, user_full_name: str, user_query: str) -> Dict[str, Any]:
    """
    Main entry point for handling user queries:
    1. Retrieves RAG context with RBAC.
    2. Calls Groq Llama-3.3 with tools.
    3. Handles tool execution loop if requested.
    4. Logs metrics and saves chat history.
    """
    start_time = time.time()
    tool_called_name = None
    sources_used = []

    # 1. Retrieve RAG context strictly matching the user's role
    context, retrieved_sources = retrieve_context(user_query, user_role=user_role, top_k=5)

    # 2. Build messages array with system prompt
    system_prompt = build_system_prompt(user_role, user_full_name, context)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query}
    ]

    try:
        # 3. Call LLM with tool definitions
        response = groq_client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=AVAILABLE_TOOLS_SCHEMA,
            tool_choice="auto",
            temperature=0.1
        )

        response_message = response.choices[0].message
        tool_calls = response_message.tool_calls

        # 4. Handle Tool Execution if LLM decided to invoke a tool
        if tool_calls:
            tool_call = tool_calls[0]
            tool_called_name = tool_call.function.name

            if tool_called_name == "create_support_ticket":
                args = json.loads(tool_call.function.arguments)
                tool_result = execute_create_support_ticket(
                    username=username,
                    title=args.get("title", "Support Request"),
                    description=args.get("description", user_query),
                    priority=args.get("priority", "Medium")
                )

                # Feed tool output back to the LLM to generate a natural user response
                messages.append(response_message)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": tool_called_name,
                    "content": json.dumps(tool_result)
                })

                follow_up = groq_client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=messages,
                    temperature=0.1
                )
                final_answer = follow_up.choices[0].message.content

        else:
            final_answer = response_message.content
            if context and "I do not have access to this information" not in final_answer:
                sources_used = retrieved_sources

        status = "SUCCESS"

    except Exception as e:
        final_answer = f"An error occurred while processing your request: {str(e)}"
        status = f"ERROR: {str(e)}"

    latency = round(time.time() - start_time, 2)

    # 5. Persist to SQLite Chat History & Audit Logs
    sources_str = ", ".join(sources_used) if sources_used else ""
    save_chat_message(username=username, role="user", content=user_query)
    save_chat_message(username=username, role="assistant", content=final_answer, sources=sources_str)
    log_audit(
        username=username,
        user_role=user_role,
        query=user_query,
        tool_called=tool_called_name,
        latency=latency,
        status=status
    )

    return {
        "answer": final_answer,
        "sources": sources_used,
        "tool_called": tool_called_name,
        "latency": latency
    }