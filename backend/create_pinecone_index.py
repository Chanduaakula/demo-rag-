"""Run once:  python create_pinecone_index.py
Creates the Pinecone serverless index (768 numbers, cosine) used by the RAG demo."""
import os
import time
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

load_dotenv()

NAME = os.getenv("PINECONE_INDEX_NAME") or "rag-demo"
DIMENSION = 768  # must match EMBEDDING_DIM in services/embeddings.py
CLOUD = os.getenv("PINECONE_CLOUD", "aws")
REGION = os.getenv("PINECONE_REGION", "us-east-1")

pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

if NAME in pc.list_indexes().names():
    print(f"Index '{NAME}' already exists. Nothing to do.")
else:
    pc.create_index(
        name=NAME,
        dimension=DIMENSION,
        metric="cosine",
        spec=ServerlessSpec(cloud=CLOUD, region=REGION),
    )
    print("Index requested. Waiting until it is ready...")
    while not pc.describe_index(NAME).status["ready"]:
        time.sleep(3)
    print(f"Index '{NAME}' is ready ({DIMENSION} dims, cosine, {CLOUD}/{REGION}).")
