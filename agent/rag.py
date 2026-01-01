from langchain.tools import tool
from langchain_qdrant import QdrantVectorStore
from langchain_core.prompts import ChatPromptTemplate
from rag.db_process import ProcessVectorDB
from langchain.agents import create_agent
from rag.LLM import llm
from agent.model import llm as groq_llm
from utils.prompt import RAG_PROMPT
DEFAULT_COLLECTION = "BANK_KNOWLEDGE"

db = ProcessVectorDB()
@tool("generation")
def generation(query: str):
    """Sinh ra câu trả lời dựa trên document retrieval"""
    docs = db.search_query(collection_name=DEFAULT_COLLECTION, query=query, k=3)
    if not docs:
        return "Hiện mình chưa có thông tin đó trong tài liệu. Tin nhắn này sẽ được chuyển tới nhân viên hỗ trợ."

    context = "\n\n".join([d.page_content for d in docs])
    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", RAG_PROMPT),
            ("human", "{input}"),
        ]
    )
    messages = qa_prompt.format_messages(question=query, context=context)
    answer = llm.invoke(messages).content.strip()

    return answer

tools = [generation]

rag_agent = create_agent(
    groq_llm,
    tools,
    system_prompt="Giữ nguyên câu trả lời được sinh ra.",
)
