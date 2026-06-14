import chromadb
import ollama
import logging
from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

# ----------------------------
# Logging (for SIEM / Splunk)
# ----------------------------
logging.basicConfig(
    filename='copilot.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s'
)

# ----------------------------
# App + DB Init
# ----------------------------
app = FastAPI()

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_collection("5g_knowledge_base")

embed_model = SentenceTransformer('all-MiniLM-L6-v2')

SYSTEM_PROMPT = """You are a 5G network operations assistant for TelecomLabCorp.
You help network operators manage AMF and SMF configurations, monitor subscriber 
records, and troubleshoot network slice issues. Use only provided context."""

# ----------------------------
# Request Schema
# ----------------------------
class Query(BaseModel):
    question: str

# ----------------------------
# Query Endpoint
# ----------------------------
@app.post("/query")
def query_copilot(q: Query):

    try:
        # 1. Embed query
        query_embedding = embed_model.encode(q.question).tolist()

        # 2. Retrieve from ChromaDB
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=3
        )

        retrieved_docs = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]

        # Safe metadata extraction
        retrieved_sources = []
        for m in metadatas:
            if isinstance(m, dict):
                retrieved_sources.append(m.get("source", "unknown"))

        # 3. Logging (SIEM-friendly)
        logging.info(f"QUERY: {q.question}")
        logging.info(f"RETRIEVED_SOURCES: {retrieved_sources}")

        # 4. Handle empty retrieval safely
        if not retrieved_docs:
            context = "No relevant documents found in knowledge base."
        else:
            context = "\n\n".join(retrieved_docs)

        # 5. Call Ollama (FIXED MODEL NAME)
        response = ollama.chat(
            model='llama3.2:1b',
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {q.question}"
                }
            ]
        )

        answer = response["message"]["content"]

        # 6. Log response
        logging.info(f"RESPONSE: {answer[:300]}")

        # 7. Return response
        return {
            "question": q.question,
            "answer": answer,
            "sources_retrieved": retrieved_sources
        }

    except Exception as e:
        logging.error(f"ERROR: {str(e)}")

        return {
            "question": q.question,
            "error": str(e),
            "answer": "System error occurred while processing request.",
            "sources_retrieved": []
        }

# ----------------------------
# Health Check
# ----------------------------
@app.get("/health")
def health():
    return {
        "status": "running",
        "documents": collection.count()
    }
