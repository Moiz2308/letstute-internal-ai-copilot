import os
import glob
from typing import List, Dict, Tuple
from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions

load_dotenv()

CHROMA_PERSIST_DIR = "chroma_db"
COLLECTION_NAME = "letstute_docs"

# 100% Free Local Embeddings (runs on device, no API key needed)
local_ef = embedding_functions.DefaultEmbeddingFunction()

# Persistent ChromaDB client
chroma_client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)


def simple_chunk_text(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> List[str]:
    """Splits text into sliding-window chunks with character overlap."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end].strip())
        start += chunk_size - chunk_overlap
    return [c for c in chunks if len(c) > 30]


def build_vector_store():
    """Reads markdown files, chunks them, tags metadata, and indexes in ChromaDB with local embeddings."""
    try:
        chroma_client.delete_collection(name=COLLECTION_NAME)
    except Exception:
        pass

    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=local_ef,
        metadata={"hnsw:space": "cosine"}
    )

    documents_to_process = [
        {"dir": "data/employee_docs", "access_level": "employee"},
        {"dir": "data/admin_docs", "access_level": "admin"}
    ]

    all_chunks = []
    all_metadatas = []
    all_ids = []

    for doc_group in documents_to_process:
        folder = doc_group["dir"]
        access_level = doc_group["access_level"]
        files = glob.glob(os.path.join(folder, "*.md"))

        for file_path in files:
            file_name = os.path.basename(file_path)
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            file_chunks = simple_chunk_text(content)
            for idx, chunk in enumerate(file_chunks):
                chunk_id = f"{file_name}_{idx}"
                all_chunks.append(chunk)
                all_metadatas.append({
                    "source": file_name,
                    "access_level": access_level
                })
                all_ids.append(chunk_id)

    if not all_chunks:
        print("[RAG] No documents found to index.")
        return

    print(f"[RAG] Generating local embeddings for {len(all_chunks)} chunks...")
    collection.add(
        ids=all_ids,
        documents=all_chunks,
        metadatas=all_metadatas
    )
    print(f"[RAG] Successfully indexed {len(all_chunks)} chunks into ChromaDB.")


def retrieve_context(query: str, user_role: str, top_k: int = 3) -> Tuple[str, List[str]]:
    """
    Retrieves context strictly honoring the user's role:
    - employee: only chunks where access_level == 'employee'
    - admin: all chunks (employee and admin)
    """
    try:
        collection = chroma_client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=local_ef
        )
    except Exception:
        build_vector_store()
        collection = chroma_client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=local_ef
        )

    where_filter = None
    if user_role == "employee":
        where_filter = {"access_level": "employee"}

    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where=where_filter
    )

    documents = results["documents"][0] if results["documents"] else []
    metadatas = results["metadatas"][0] if results["metadatas"] else []

    context_parts = []
    sources = set()

    for doc, meta in zip(documents, metadatas):
        context_parts.append(f"[Source: {meta['source']}]\n{doc}")
        sources.add(meta['source'])

    context_str = "\n\n---\n\n".join(context_parts)
    return context_str, list(sources)