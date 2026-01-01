import os
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain.agents import create_agent
from agent.model import llm
# nếu dùng OpenAI
from langchain_core.messages import HumanMessage
DB_URI = "mysql+pymysql://bank_agent:123456@127.0.0.1:3306/demo_bank"

db = SQLDatabase.from_uri(
    DB_URI,
    include_tables=["users", "bank_accounts", "transactions"],  # giới hạn bảng
)


toolkit = SQLDatabaseToolkit(db=db, llm=llm)
tools = toolkit.get_tools()
for tool in tools:
    print(f"{tool.name}: {tool.description}\n")

# Prompt guardrails (siêu quan trọng)
SQL_PROMPT = """
Bạn là SQL Agent cho hệ thống ngân hàng demo.
- CHỈ được dùng SELECT. Tuyệt đối không dùng INSERT/UPDATE/DELETE/DROP/ALTER.
- Luôn giới hạn dữ liệu theo user_id được cung cấp (không được truy vấn dữ liệu user khác), có thể liên kết tới bảng khác thông quá foreign key.
- Mặc định LIMIT 50 nếu query trả nhiều dòng.
Các Schema sẽ được sử dụng chủ yếu:
users(id, full_name, phone_number)
bank_accounts(user_id, account_no, bank_code, balance_vnd)
transactions(from_account_no, to_account_no, amount_vnd, status, created_at, note)
Quy ước: 1 user chỉ có 1 bank_accounts.
"""


sql_agent = create_agent(
    llm,
    tools,
    system_prompt=SQL_PROMPT,
)

def ask_sql_agent(question: str, user_id: int) -> str:
    user_text = f"[user_id={user_id}] {question}"
    result = sql_agent.invoke({"messages": [HumanMessage(content=user_text)]})
    return result["messages"][-1].content
#
if __name__ == "__main__":
    print(ask_sql_agent("Số tài khoản của tôi là gì?", user_id=1))
#     # question = "Số dư tài khoản của tôi là bao nhiêu?"
#     #
#     # for step in agent.stream(
#     #         {"messages": [{"role": "user", "content": question}]},
#     #         stream_mode="values",
#     # ):
#     #     step["messages"][-1].pretty_print()
#     #
#     # from langchain_core.messages import HumanMessage

