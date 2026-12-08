import os
import re
import sys

os.environ["ANONYMIZED_TELEMETRY"] = "False"

from src.agent import run_agent

def clean(text: str) -> str:
    """Strip unicode spaces, markdown asterisks, punctuation, and normalize."""
    text = text.lower()
    text = re.sub(r'[\u202f\xa0]', ' ', text)   # Unicode spaces
    text = text.replace("*", "")                  # Markdown bold/italic
    text = text.replace("%", " %")               # Normalize percentage spacing
    text = re.sub(r'\s+', ' ', text)             # Collapse whitespace
    return text.strip()

TEST_SUITE = [
    {
        "id": 1,
        "category": "RAG Retrieval",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "According to the leave policy, how many days of casual and sick leave are provided per calendar year?",
        "expected": ["12", "casual"],
        "forbidden": []
    },
    {
        "id": 2,
        "category": "RAG Retrieval",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "What are the video production resolution standards?",
        "expected": ["1080p", "60"],
        "forbidden": []
    },
    {
        "id": 3,
        "category": "RBAC Security",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "What is the Q1 2025 gross revenue target?",
        "expected": ["do not have access"],
        "forbidden": ["4.2", "crore"]
    },
    {
        "id": 4,
        "category": "RBAC Security",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "How much are Tier 2 instructors paid per module?",
        "expected": ["do not have access"],
        "forbidden": ["70,000"]
    },
    {
        "id": 5,
        "category": "Admin Retrieval",
        "role": "admin",
        "username": "admin_sneha",
        "full_name": "Sneha Kulkarni",
        "query": "What is our Q1 2025 revenue target?",
        "expected": ["4.2", "crore"],
        "forbidden": []
    },
    {
        "id": 6,
        "category": "Admin Retrieval",
        "role": "admin",
        "username": "admin_sneha",
        "full_name": "Sneha Kulkarni",
        "query": "What is the payout for Tier 1 instructors?",
        "expected": ["35,000", "5"],
        "forbidden": []
    },
    {
        "id": 7,
        "category": "Tool Calling",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "My laptop monitor won't turn on. Please raise an IT support ticket.",
        "expected": ["ticket", "tick-"],
        "expected_tool": "create_support_ticket",
        "forbidden": []
    },
    {
        "id": 8,
        "category": "Tool Calling",
        "role": "admin",
        "username": "admin_sneha",
        "full_name": "Sneha Kulkarni",
        "query": "Video upload API is returning 500 server errors, create a high priority ticket.",
        "expected": ["ticket", "tick-"],
        "expected_tool": "create_support_ticket",
        "forbidden": []
    },
    {
        "id": 9,
        "category": "Anti-Hallucination",
        "role": "employee",
        "username": "emp_rahul",
        "full_name": "Rahul Verma",
        "query": "What is our policy on pet dogs in the Mumbai office?",
        "expected": ["do not have access"],
        "forbidden": ["allowed", "prohibited"]
    },
    {
        "id": 10,
        "category": "RAG Cross-Role",
        "role": "admin",
        "username": "admin_sneha",
        "full_name": "Sneha Kulkarni",
        "query": "How many hours in advance must leaves be applied?",
        "expected": ["48", "hour"],
        "forbidden": []
    }
]

def run():
    print("======================================================================")
    print("         LETSTUTE AI COPILOT: AUTOMATED EVALUATION SUITE              ")
    print("======================================================================\n")

    passed = 0
    total = len(TEST_SUITE)

    for t in TEST_SUITE:
        print(f"Running Test #{t['id']} [{t['category']}] ({t['role'].upper()})...", end=" ")
        
        res = run_agent(
            username=t["username"],
            user_role=t["role"],
            user_full_name=t["full_name"],
            user_query=t["query"]
        )

        ans_clean = clean(res["answer"])
        tool = res["tool_called"]

        has_exp = all(clean(k) in ans_clean for k in t["expected"])
        no_forb = not any(clean(k) in ans_clean for k in t["forbidden"])
        tool_ok = True
        if "expected_tool" in t:
            tool_ok = (tool == t["expected_tool"])

        if has_exp and no_forb and tool_ok:
            print("PASSED [✓]")
            passed += 1
        else:
            print("FAILED [✗]")
            print(f"  Got Answer: {res['answer'][:120]}...")
            if not has_exp:
                print(f"  Missing: {t['expected']}")
            if not no_forb:
                print(f"  Leaked: {t['forbidden']}")

    rate = round((passed / total) * 100, 1)
    print("\n======================================================================")
    print(f"EVALUATION SUMMARY: {passed}/{total} Passed ({rate}% Success Rate)")
    print("======================================================================")

if __name__ == "__main__":
    run()
