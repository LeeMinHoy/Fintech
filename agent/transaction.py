# bank_service.py
from decouple import config
import mysql.connector
from langchain.tools import tool
from agent.model import llm
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage

MYSQL_HOST = config("MYSQL_HOST", default="127.0.0.1")
MYSQL_PORT = int(config("MYSQL_PORT", default=3306))
MYSQL_USER = config("MYSQL_USER", default="dbeaver")
MYSQL_PASSWORD = config("MYSQL_PASSWORD", default="123456")
MYSQL_DB = config("MYSQL_DB", default="demo_bank")


def _conn():
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DB,
    )


def get_user_info(user_id: int) -> dict | None:
    """1 user có 1 account. Trả về {account_no, bank_code, balance_vnd}."""
    conn = _conn()
    cur = conn.cursor(dictionary=True)
    cur.execute(
        """
        SELECT account_no, bank_code, balance_vnd
        FROM bank_accounts
        WHERE user_id=%s
        LIMIT 1
        """,
        (user_id,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row

def account_exists(bank_code: str, account_no: str) -> bool:
    conn = _conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT 1
        FROM bank_accounts
        WHERE bank_code=%s AND account_no=%s
        LIMIT 1
        """,
        (bank_code, account_no),
    )
    ok = cur.fetchone() is not None
    cur.close()
    conn.close()
    return ok

def create_transfer_atomic(
    from_account_no: str,
    to_account_no: str,
    amount_vnd: int,
    note: str | None = None,
) -> dict:
    if amount_vnd <= 0:
        return {"ok": False, "error": "Số tiền phải > 0."}
    if from_account_no == to_account_no:
        return {"ok": False, "error": "Tài khoản gửi và nhận không được trùng nhau."}

    conn = _conn()
    conn.start_transaction()
    try:
        cur = conn.cursor(dictionary=True)

        cur.execute(
            """
            SELECT account_no, balance_vnd
            FROM bank_accounts
            WHERE account_no=%s
            FOR UPDATE
            """,
            (from_account_no,),
        )
        from_row = cur.fetchone()
        if not from_row:
            conn.rollback()
            return {"ok": False, "error": "Tài khoản gửi không tồn tại."}

        cur.execute(
            """
            SELECT account_no, balance_vnd
            FROM bank_accounts
            WHERE account_no=%s
            FOR UPDATE
            """,
            (to_account_no,),
        )
        to_row = cur.fetchone()
        if not to_row:
            conn.rollback()
            return {"ok": False, "error": "Tài khoản nhận không tồn tại."}

        if from_row["balance_vnd"] < amount_vnd:
            conn.rollback()
            return {"ok": False, "error": "Số dư không đủ để thực hiện giao dịch."}

        cur.execute(
            "UPDATE bank_accounts SET balance_vnd = balance_vnd - %s WHERE account_no=%s",
            (amount_vnd, from_account_no),
        )
        cur.execute(
            "UPDATE bank_accounts SET balance_vnd = balance_vnd + %s WHERE account_no=%s",
            (amount_vnd, to_account_no),
        )

        cur.execute(
            """
            INSERT INTO transactions (from_account_no, to_account_no, amount_vnd, note, status)
            VALUES (%s, %s, %s, %s, 'SUCCESS')
            """,
            (from_account_no, to_account_no, amount_vnd, note),
        )
        conn.commit()
        cur.close()
        conn.close()
        return {"ok": True}
    except Exception as e:
        conn.rollback()
        conn.close()
        return {"ok": False, "error": str(e)}


@tool("get_user_account_info")
def get_user_account_info(user_id: int) -> dict:
    """Trả về account_no + bank_code của user."""
    row = get_user_info(user_id)
    return row or {}

@tool("check_recipient_exists")
def check_recipient_exists(bank_code: str, account_no: str) -> str:
    """Check tồn tại của account nhận tiền theo (bank_code, account_no)."""
    return "YES" if account_exists(bank_code, account_no) else "NO"

@tool("create_transfer")
def create_transfer(from_account_no: str, to_account_no: str, amount_vnd: int, note: str = "") -> str:
    """Chuyển tiền từ account_no của user sang to_account_no với số tiền amount_vnd (VND) cùng với note."""
    res = create_transfer_atomic(from_account_no, to_account_no, amount_vnd, note)
    if not res["ok"]:
        return f"TRANSFER_FAILED: {res['error']}"
    return f"TRANSFER_SUCCESS"



TRANSFER_SYSTEM_PROMPT = """
Bạn là Transfer Agent của ngân hàng.
Nhiệm vụ: hỗ trợ chuyển khoản nội bộ bằng DB.


Các thông tin cần đủ để thực hiện chuyển khoản:
- from_account_no: tài khoản gửi (lấy từ user_id qua tool get_user_account_info)
- to_account_no: tài khoản nhận (người dùng cung cấp)
- to_bank_code: ngân hàng nhận (tùy chọn). Nếu user không cung cấp, mặc định = bank_code của user.
- amount_vnd: số tiền (bắt buộc)
- note: nội dung (tùy chọn)

Quy tắc bắt buộc:
1) Nếu thiếu from_account_no hoặc bank_code của user: gọi tool get_user_account_info(user_id) để lấy {account_no, bank_code}.
2) Nếu user không nêu to_bank_code: đặt to_bank_code = bank_code của user.
3) Nếu thiếu to_account_no hoặc amount_vnd: hỏi lại đúng phần còn thiếu (ngắn gọn, 1-2 câu).
4) Trước khi gọi create_transfer, bắt buộc gọi check_recipient_exists(to_bank_code, to_account_no).
   - Nếu kết quả NO: KHÔNG chuyển tiền. Yêu cầu user nhập lại số tài khoản nhận. Nếu user đang muốn chuyển khác ngân hàng, hỏi thêm bank_code của ngân hàng nhận.
5) Khi đủ thông tin và recipient tồn tại, hãy xác nhận lại cho user theo format: 'Xác nhận chuyển <amount_vnd> VND đến <to_account_no> (bank=<to_bank_code>), nội dung: <note>'
Nếu user đồng ý và đã tool check_recipient_exists đã pass. Gọi create_transfer(from_account_no, to_account_no, amount_vnd, note) và thực hiện chuyển tiền.
   Lưu ý: bank_code chỉ dùng để kiểm tra recipient, KHÔNG lưu vào transactions.
""".strip()


tools = [get_user_account_info, check_recipient_exists, create_transfer]
for tool in tools:
    print(f"{tool.name}: {tool.description}\n")

transfer_agent = create_agent(
    llm,
    tools,
    system_prompt=TRANSFER_SYSTEM_PROMPT,
)
history=[]

# def ask_sql_agent(question: str, user_id: int) -> str:
#     user_text = f"[user_id={user_id}] {question}"
#     result = transfer_agent.invoke({"messages": [HumanMessage(content=user_text)]})
#     return result["messages"][-1].content
#
# if __name__ == "__main__":
#     print(ask_sql_agent("Hãy chuyển cho tôi 50.000 sang tài khoản 2071631234 của Vbpank với nội dung: Le Minh Khoi chuyen tien?", user_id=1))

# Cập nhật hàm ask_sql_agent để nhận và trả về history
def ask_sql_agent(question: str, user_id: int, chat_history: list):
    # Nếu là tin nhắn đầu tiên, thêm context user_id
    if not chat_history:
        user_text = f"[user_id={user_id}] {question}"
    else:
        user_text = question

    # Thêm câu hỏi mới vào history
    chat_history.append(HumanMessage(content=user_text))

    # Gọi Agent
    result = transfer_agent.invoke({"messages": chat_history})

    # Lấy phản hồi từ Agent (AIMessage)
    ai_response = result["messages"][-1]

    # Cập nhật history với phản hồi của AI để dùng cho lượt sau
    chat_history.append(ai_response)

    return ai_response.content, chat_history


# if __name__ == "__main__":
#     conversation_history = []
#     user_id_demo = 1
#
#     # --- LƯỢT 1: Yêu cầu chuyển tiền ---
#     print(">>> User: Chuyển tiền...")
#     response_1, conversation_history = ask_sql_agent(
#         "Hãy chuyển cho tôi 50.000 sang tài khoản 2071631234 của Vbpank với nội dung: Demo chuyen tien",
#         user_id_demo,
#         conversation_history
#     )
#     print(f"Agent: {response_1}\n")
#     # Lúc này Agent sẽ hỏi: "Xác nhận chuyển...?"
#
#     # --- LƯỢT 2: Xác nhận (Trigger tool chạy thật) ---
#     print(">>> User: Đồng ý")
#     response_2, conversation_history = ask_sql_agent(
#         "Đồng ý",
#         user_id_demo,
#         conversation_history
#     )
#     print(f"Agent: {response_2}")
#     # Lúc này tool create_transfer mới được gọi và DB mới update


