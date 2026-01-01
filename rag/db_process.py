from qdrant_client import QdrantClient
from decouple import config
from qdrant_client.models import VectorParams, Distance
from rag.LLM import doc_embeddings_model
from langchain_text_splitters import CharacterTextSplitter, RecursiveCharacterTextSplitter
from langchain_qdrant import QdrantVectorStore
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from uuid import uuid4
from qdrant_client.models import Filter, FieldCondition, MatchValue


QDRANT_HOST = config('QDRANT_HOST')
QDRANT_POST = config('QDRANT_PORT')

DB_CLIENT = QdrantClient(host=QDRANT_HOST,
                         port=QDRANT_POST)

DEFAULT_COLLECTION = "BANK_KNOWLEDGE"

class ProcessVectorDB:
    def __init__(self):
        self.client = DB_CLIENT

    def insert(self, content: str, collection_name: str, source_name: str, uploaded_at: str | None = None):
        existing = {c.name for c in self.client.get_collections().collections}
        vector_size = len(doc_embeddings_model.embed_query("dim_check"))
        if collection_name not in existing:
            self.client.create_collection(collection_name=collection_name,
                                          vectors_config=VectorParams(size=vector_size,
                                                                      distance=Distance.COSINE))

        vector_store = QdrantVectorStore(
            client=self.client,
            collection_name=collection_name,
            embedding=doc_embeddings_model,
        )

        # splitter = CharacterTextSplitter(separator="\n\n",
        #                                  chunk_size=1000,
        #                                  chunk_overlap=200,
        #                                  length_function=len,
        #                                  is_separator_regex=False,
        #                                  )
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

        chunks = splitter.create_documents([content])
        if not chunks:
            raise ValueError("No chunks created (empty content?)")

        if uploaded_at is None:
            uploaded_at = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()

        if source_name:
            for doc in chunks:
                doc.metadata = {**(doc.metadata or {}), "source_name": source_name, "uploaded_at": uploaded_at}

        uuids = [str(uuid4()) for _ in range(len(chunks))]
        print("n_chunks:", len(chunks))
        print("ids:", len(uuids))
        vector_store.add_documents(documents=chunks, ids=uuids)

    def search_query(self, collection_name, query, k):
        vector_store = QdrantVectorStore(
            client=self.client,
            collection_name=collection_name,
            embedding=doc_embeddings_model,
        )
        results = vector_store.similarity_search(query, k=k)
        return results

    def delete_file(self, collection_name: str, source_name: str):
        flt = Filter(
            must=[FieldCondition(key="source_name", match=MatchValue(value=source_name))]
        )
        self.client.delete(collection_name=collection_name, points_selector=flt, wait=True)

