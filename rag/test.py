from qdrant_client import QdrantClient
from LLM import doc_embeddings_model
from db_process import ProcessVectorDB
client = QdrantClient(host="localhost", port=6333)

query = "Link facebook của ngân hàng là gì?"
vec = doc_embeddings_model.embed_query(query)  # list[float]
# vector_size = len(doc_embeddings_model.embed_query("dim_check"))
# print(vector_size)
# print(vec)
# hits = client.query_points(
#     collection_name="BANK_KNOWLEDGE",
#     query=vec,
#     limit=3,
#     with_payload=True
# ).points
db = ProcessVectorDB()
docs = db.search_query(collection_name="BANK_KNOWLEDGE", query=query, k=3)
if not docs:
    print("Hiện mình chưa có thông tin đó trong tài liệu. Tin nhắn này sẽ được chuyển tới nhân viên hỗ trợ.")
print(docs)
# context = "\n\n".join([d.page_content for d in docs])
# print(context)
# print(hits)
# for hit in hits:
#     print(hit.payload, "score:", hit.score)
