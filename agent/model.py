from langchain_google_genai import GoogleGenerativeAI, GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from decouple import config
from langchain_groq import ChatGroq
# GOOGLE_API_KEY = config('GOOGLE_API_KEY')
# model_generative_name = "gemini-2.0-flash-lite"
# llm = ChatGoogleGenerativeAI(
#     model="gemini-2.0-flash-lite",
#     temperature=0,
#     google_api_key=GOOGLE_API_KEY,  # hoặc để env var
# )
# llm = ChatGroq(
#     model_name="llama-3.3-70b-versatile",
#     temperature=0
# )
llm = ChatGroq(
    model_name="openai/gpt-oss-120b",
    temperature=0
)


