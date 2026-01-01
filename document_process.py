import streamlit as st
import time
import tempfile
import os
import pandas as pd
from pathlib import Path
import re

from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader
from qdrant_client.http.exceptions import UnexpectedResponse

from rag.db_process import ProcessVectorDB, DEFAULT_COLLECTION

db = ProcessVectorDB()

st.set_page_config(page_title="Document Manager", page_icon="📄", layout="wide")


def show_content(text: str):
    st.text_area("Content", text, height=450)


def load_document_text(uploaded_file) -> str:
    os.makedirs("tmp", exist_ok=True)  # ✅ tạo thư mục nếu chưa có

    ext = Path(uploaded_file.name).suffix.lower()  # ".pdf" hoặc ".docx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext, dir="tmp") as tmp_file:
        tmp_file.write(uploaded_file.getvalue())   # ✅ ổn định hơn uploaded_file.read()
        temp_file_path = tmp_file.name

    try:
        if ext == ".pdf":
            loader = PyPDFLoader(temp_file_path)
        elif ext == ".docx":
            loader = Docx2txtLoader(temp_file_path)
        else:
            raise ValueError("Unsupported file type")

        documents = loader.load()
        return "\n".join(d.page_content for d in documents)

    finally:
        try:
            os.remove(temp_file_path)
        except Exception:
            pass


def sanitize_source_name(name: str) -> str:
    """Tên file để lưu metadata (giữ nguyên cho user), nhưng có thể chuẩn hoá nếu muốn."""
    return name.strip()


tab_insert, tab_list, tab_search = st.tabs(["Insert Document", "Document List", "Search"])


# -----------------------
# Tab: Document List (xoá theo source_name)
# -----------------------
with tab_list:
    st.title("Document List (by source_name)")

    st.caption(f"Collection: `{DEFAULT_COLLECTION}`")

    # Qdrant không có API "list distinct source_name" sẵn theo payload trong code backend hiện tại.
    # Vì vậy cách đơn giản cho demo: bạn tự lưu danh sách source_name ở local file hoặc DB.
    # Ở đây mình demo tối giản: user nhập source_name để xoá.
    source_to_delete = st.text_input("Nhập tên file (source_name) để xoá khỏi collection:")

    if st.button("Delete by source_name", type="primary", disabled=not source_to_delete):
        with st.spinner("Deleting..."):
            try:
                db.delete_file(collection_name=DEFAULT_COLLECTION, source_name=source_to_delete)
                st.success(f"Deleted chunks where source_name = {source_to_delete}")
            except Exception as e:
                st.error(str(e))


# -----------------------
# Tab: Insert Document (upload -> insert)
# -----------------------
with tab_insert:
    st.title("Upload Document")

    uploaded_file = st.file_uploader(
        "Tải lên file pdf hoặc docx:",
        type=["pdf", "docx"]
    )

    if uploaded_file is not None:
        source_name = sanitize_source_name(uploaded_file.name)

        col1, col2, col3 = st.columns([1, 1, 2])

        with col1:
            if st.button("Show content"):
                text = load_document_text(uploaded_file)
                show_content(text)

        with col2:
            if st.button("Insert to Database", type="primary"):
                with st.spinner("Processing..."):
                    try:
                        text = load_document_text(uploaded_file)
                        # ✅ insert theo backend mới: collection cố định + metadata source_name/uploaded_at
                        db.insert(
                            content=text,
                            collection_name=DEFAULT_COLLECTION,
                            source_name=source_name,
                            uploaded_at=None,  # backend tự set Asia/Ho_Chi_Minh
                        )
                        st.success("Insert completed successfully!")
                        time.sleep(0.8)
                        st.rerun()
                    except UnexpectedResponse as e:
                        st.error(f"Qdrant error: {e}")
                    except Exception as e:
                        st.error(str(e))

        with col3:
            st.info(
                f"Metadata sẽ được gắn:\n"
                f"- source_name: `{source_name}`\n"
                f"Into collection: `{DEFAULT_COLLECTION}`"
            )


# -----------------------
# Tab: Search (test similarity)
# -----------------------
with tab_search:
    st.title("Search in Vector DB")

    st.caption(f"Collection: `{DEFAULT_COLLECTION}`")

    query = st.text_input("Nhập câu hỏi / query:")
    if st.button("Search", disabled=not query):
        with st.spinner("Searching..."):
            try:
                results = db.search_query(DEFAULT_COLLECTION, query)
                if not results:
                    st.warning("No results.")
                else:
                    for i, r in enumerate(results, start=1):
                        st.subheader(f"Result {i}")
                        st.write(r.page_content)
                        st.json(r.metadata or {})
            except Exception as e:
                st.error(str(e))
