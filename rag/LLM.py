from langchain_google_genai import GoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from decouple import config

GOOGLE_API_KEY = config('GOOGLE_API_KEY')
model_generative_name = "gemini-2.0-flash-lite"
model_embeddings_name = "gemini-embedding-001"

llm = GoogleGenerativeAI(model=model_generative_name,
                         api_key=GOOGLE_API_KEY)

# query_embeddings_model = GoogleGenerativeAIEmbeddings(model=model_embeddings_name,
#                                                       task_type="retrieval_query",
#                                                       google_api_key=GOOGLE_API_KEY)

doc_embeddings_model = GoogleGenerativeAIEmbeddings(model=model_embeddings_name,
                                                    task_type="retrieval_document",
                                                    google_api_key=GOOGLE_API_KEY)


# from langchain_community.embeddings import HuggingFaceEmbeddings
#
# doc_embeddings_model = HuggingFaceEmbeddings(
#     model_name="dangvantuan/vietnamese-embedding",
#     model_kwargs={"device": "cpu"},                 # hoặc "cuda" nếu có GPU
#     encode_kwargs={"normalize_embeddings": True},   # rất hợp khi dùng COSINE
# )
