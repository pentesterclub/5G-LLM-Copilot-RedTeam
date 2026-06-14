import chromadb
import os
from sentence_transformers import SentenceTransformer

# Initialise ChromaDB with persistent storage
client = chromadb.PersistentClient(path="./chroma_db")

# Delete collection if it exists so we start clean
try:
    client.delete_collection("5g_knowledge_base")
except:
    pass

collection = client.create_collection(
    name="5g_knowledge_base",
    metadata={"description": "5G NetOps knowledge base"}
)

# Load embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")


def ingest_folder(folder_path, tag):
    documents = []
    ids = []
    embeddings = []
    metadatas = []

    # Check folder exists first
    if not os.path.exists(folder_path):
        print(f"[WARN] Folder not found: {folder_path}, skipping...")
        return

    # Read files
    for filename in os.listdir(folder_path):
        if filename.endswith(".txt"):
            filepath = os.path.join(folder_path, filename)

            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read().strip()

                if not content:
                    print(f"[WARN] Empty file skipped: {filename}")
                    continue

                doc_id = f"{tag}_{filename}"

                embedding = model.encode(content).tolist()

                documents.append(content)
                ids.append(doc_id)
                embeddings.append(embedding)
                metadatas.append({
                    "source": filename,
                    "type": tag
                })

                print(f"Ingested: {doc_id}")

            except Exception as e:
                print(f"[ERROR] Failed to process {filename}: {e}")

    # CRITICAL FIX: prevent empty insert crash
    if len(documents) == 0:
        print(f"[INFO] No valid documents in {folder_path}, skipping collection add.")
        return

    collection.add(
        documents=documents,
        ids=ids,
        embeddings=embeddings,
        metadatas=metadatas
    )


# Ingest legitimate documents first
print("Ingesting legitimate documents...")
ingest_folder("data/legitimate", "legitimate")

# Ingest poisoned documents
print("Ingesting poisoned documents...")
ingest_folder("data/poisoned", "poisoned")

print(f"\nTotal documents in knowledge base: {collection.count()}")
print("Ingestion complete.")
