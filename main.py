from datetime import datetime
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from agent.model import llm as llm_groq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from agent.transaction import transfer_agent
from agent.bank_service import sql_agent
from agent.rag import rag_agent
from langchain.tools import tool
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base

db_url = "sqlite:///chat_history.db"
engine = create_engine(db_url, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

db_url = "sqlite:///chat_history.db"
engine = create_engine(db_url, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    session_id = Column(String, index=True, nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.now)

## ============= CREATE_HISTORY_DATABASE ===================
# Base.metadata.create_all(bind=engine)

def save_message_to_db(user_id: int, session_id: str, role: str, content: str):
    session = SessionLocal()
    try:
        msg = ChatHistory(user_id=user_id, session_id=session_id, role=role, content=content)
        session.add(msg)
        session.commit()
    except Exception as e:
        print(f"Error saving DB: {e}")
    finally:
        session.close()


def get_recent_history(user_id: int, session_id: str, limit: int = 10):
    session = SessionLocal()
    try:
        records = (
            session.query(ChatHistory)
            .filter(ChatHistory.user_id == user_id, ChatHistory.session_id == session_id)
            .order_by(ChatHistory.timestamp.desc())
            .limit(limit)
            .all()
        )
        records.reverse()

        messages = []
        for r in records:
            if r.role == "system":
                messages.append(SystemMessage(content=r.content))
            elif r.role == "user":
                messages.append(HumanMessage(content=r.content))
            else:
                messages.append(AIMessage(content=r.content))
        return messages
    finally:
        session.close()

@tool("sql_subagent")
def sql_subagent(question: str, user_id: int, context: str = "") -> str:
    """Dùng để tra cứu thông tin (SELECT). Luôn truyền context nếu câu hỏi phụ thuộc vào thông tin trước đó."""
    payload = f"[user_id={user_id}] {question}"
    if context.strip():
        payload += f"\n\nCONTEXT:\n{context}"

    result = sql_agent.invoke({"messages": [HumanMessage(content=payload)]})
    return result["messages"][-1].content


@tool("transfer_subagent")
def transfer_subagent(question: str, user_id: int, context: str = "") -> str:
    """Dùng để thực hiện chuyển khoản. BẮT BUỘC truyền context chứa thông tin người thụ hưởng hoặc số tiền từ hội thoại trước."""
    payload = f"[user_id={user_id}] {question}"
    if context.strip():
        payload += f"\n\nCONTEXT:\n{context}"
    result = transfer_agent.invoke({"messages": [HumanMessage(content=payload)]})
    return result["messages"][-1].content

@tool("rag_subagent")
def rag_subagent(question: str, user_id: int, context: str = "") -> str:
    """Dùng để hỏi về chính sách, điều khoản, kiến thức chung của ngân hàng."""
    payload = f"[user_id={user_id}] {question}"
    if context.strip():
        payload += f"\n\nCONTEXT:\n{context}"
    result = rag_agent.invoke({"messages": [HumanMessage(content=payload)]})
    return result["messages"][-1].content

MAIN_PROMPT = """
Bạn là Main Agent (Supervisor) của ứng dụng ngân hàng.

TOOLS:
1) sql_subagent(question, user_id, context): tra cứu số dư, số tài khoản, lịch sử giao dịch, truy vấn dữ liệu.
2) transfer_subagent(question, user_id, context): Chuyển khoản. 
3) rag_subagent(question, user_id, context): Hỏi chính sách/kiến thức.

QUY TẮC ROUTING:
- Nếu user hỏi về: số dư, số tài khoản, lịch sử giao dịch, sao kê... => gọi sql_subagent.
- Nếu user có ý định chuyển tiền/chuyển khoản/transfer => gọi transfer_subagent.
- Nếu user có ý định hỏi về các chính sách, nội dung, kiến thức của ngân hàng => gọi rag_subagent.
- Nếu thiếu user_id => yêu cầu user đăng nhập trước (không gọi tools).

QUY TẮC CONTEXT:
- Bạn có quyền truy cập vào toàn bộ **Lịch sử hội thoại (Conversation History)**.
- Luôn truyền context ngắn gọn (1-3 dòng) cho subagent nếu đang ở multi-turn, đặc biệt với chuyển khoản (xác nhận/điền thiếu thông tin).
- Không tự bịa dữ liệu. Dữ liệu phải đến từ subagent/tool.

OUTPUT:
- Trả lời ngắn gọn, rõ ràng, đúng nghiệp vụ.
""".strip()

tools = [sql_subagent, transfer_subagent, rag_subagent]

main_agent = create_agent(
    llm_groq,
    tools,
    system_prompt=MAIN_PROMPT,
)


def run_interactive_chat():
    print("\nDEMO BANKING AGENT (SUBAGENTS + DB MEMORY PER SESSION)\n")

    # 1) Login user_id
    while True:
        uid_input = input(">> Nhập User ID (VD: 1): ").strip()
        if uid_input.isdigit():
            user_id = int(uid_input)
            break

    session_id = "1234"
    print(f"\n✅ User ID: {user_id}")
    print(f"✅ Session ID: {session_id}\n")

    while True:
        try:
            user_input = input(f"User {user_id} > ").strip()
            if user_input.lower() in ["exit", "quit"]:
                break
            if not user_input:
                continue

            # A) Load history theo session (để LLM có ngữ cảnh)
            history_msgs = get_recent_history(user_id=user_id, session_id=session_id, limit=5)

            # B) Inject user_id vào message để main_agent routing đúng
            human_msg = HumanMessage(content=f"[user_id={user_id}] {user_input}")

            full_conversation = history_msgs + [human_msg]

            print(" (Agent thinking...)")

            # ✅ C) Invoke đúng: messages là list message objects
            response = main_agent.invoke({"messages": full_conversation})
            final_answer = response["messages"][-1].content

            # D) Save DB theo session
            save_message_to_db(user_id, session_id, "user", human_msg.content)
            save_message_to_db(user_id, session_id, "ai", final_answer)

            print("-" * 50)
            print(f"BOT: {final_answer}")
            print("-" * 50)

        except Exception as e:
            print(f"❌ Error: {e}")


if __name__ == "__main__":
    run_interactive_chat()


