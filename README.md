# 🎓 LetsTute Internal AI Copilot

An enterprise-grade internal AI assistant built for **Universal Learning Aid Pvt. Ltd. (LetsTute)** featuring **Role-Based Access Control (RBAC)**, **Retrieval-Augmented Generation (RAG)** over internal company documents, **Tool/Function Calling** for automated support ticket registration, persistent user chat histories, real-time observability logging, and an automated 10-point evaluation test suite.

---

## 📌 Project Overview & Motivation
During my technical interview with the Chief AI & Strategy Officer at LetsTute, I was asked:
> *"Suppose we want to build a ChatGPT-like chatbot for internal users that can connect to external software and tools, with many users and a login system. How would you build it?"*

This repository is the fully functional prototype answering that exact question—built, evaluated, and deployed in 48 hours.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    User([User Browser]) --> UI[Streamlit Frontend]
    UI --> Auth[Auth & Session Layer]
    Auth --> DB[(SQLite Database)]
    
    Auth -->|Authenticated User & Role| Agent[AI Orchestrator - Llama 3 / Groq]
    
    Agent -->|Role-Filtered Query| RAG[RAG Engine - ChromaDB]
    RAG -->|Metadata: employee / admin| VectorDB[(Local Vector Store)]
    VectorDB -->|Top K Chunks + Sources| Agent
    
    Agent -->|Function Call Intent| Tools[Tool Execution Engine]
    Tools -->|Insert Record| DB
    Tools -.->|Optional REST Webhook| Webhook[External Systems / n8n / Slack]
    
    Agent -->|Stream Response + Citations| UI
    Agent -->|Log Latency, Query & Tool| DB