import streamlit as st
import requests
import logging
from typing import Optional
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="T&C Analyzer",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_URL = "http://localhost:8000"
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
REQUEST_TIMEOUT = 60

# Custom CSS for better UX
st.markdown("""
<style>
    .success-box {
        background-color: #d4edda;
        padding: 12px;
        border-radius: 5px;
        border-left: 4px solid #28a745;
    }
    .warning-box {
        background-color: #fff3cd;
        padding: 12px;
        border-radius: 5px;
        border-left: 4px solid #ffc107;
    }
</style>
""", unsafe_allow_html=True)

st.title("📄 Terms & Conditions Analyzer")
st.markdown("""
Automatically extract, analyze, and chat with your T&C documents.
- 📑 Extract tables and text from PDFs
- 📊 Get structured summaries with risk analysis
- 💬 Ask questions using RAG (Retrieval-Augmented Generation)
""")

# State Management
if "file_hash" not in st.session_state:
    st.session_state.file_hash = None
if "summary" not in st.session_state:
    st.session_state.summary = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_filename" not in st.session_state:
    st.session_state.current_filename = None

def check_api_health() -> bool:
    """Check if backend API is accessible."""
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        return response.status_code == 200
    except Exception as e:
        logger.warning(f"Backend health check failed: {e}")
        return False

def upload_document(file) -> Optional[tuple[str, str]]:
    """Upload and process document. Returns (file_hash, summary) or None on error."""
    try:
        if file.size > MAX_FILE_SIZE:
            st.error(f"❌ File too large. Maximum size is {MAX_FILE_SIZE / (1024*1024):.0f} MB.")
            return None
        
        files = {"file": (file.name, file.getvalue(), "application/pdf")}
        
        with st.spinner("🔄 Analyzing document & extracting tables..."):
            response = requests.post(
                f"{API_URL}/upload",
                files=files,
                timeout=REQUEST_TIMEOUT
            )
        
        if response.status_code == 200:
            data = response.json()
            return data.get("file_hash"), data.get("summary")
        elif response.status_code == 400:
            st.error(f"❌ Invalid file: {response.json().get('detail', 'Unknown error')}")
        elif response.status_code == 413:
            st.error(f"❌ {response.json().get('detail', 'File too large')}")
        else:
            st.error(f"❌ Error: {response.json().get('detail', 'Unknown error')}")
        
        return None
    
    except requests.exceptions.Timeout:
        st.error("⏱️ Request timeout. Backend is taking too long to respond.")
        return None
    except requests.exceptions.ConnectionError:
        st.error("🚫 Cannot connect to backend server. Is it running on port 8000?")
        return None
    except Exception as e:
        logger.error(f"Upload error: {e}")
        st.error(f"❌ Unexpected error: {str(e)}")
        return None

def ask_question(file_hash: str, question: str) -> Optional[str]:
    """Ask a question about the document with streaming. Returns answer or None on error."""
    try:
        payload = {
            "file_hash": file_hash,
            "question": question
        }
        
        # Use streaming endpoint
        response = requests.post(
            f"{API_URL}/chat-stream",
            json=payload,
            timeout=REQUEST_TIMEOUT,
            stream=True
        )
        
        if response.status_code == 200:
            answer = ""
            placeholder = st.empty()
            
            try:
                for line in response.iter_lines():
                    if line:
                        line = line.decode('utf-8') if isinstance(line, bytes) else line
                        if line.startswith("data: "):
                            data_str = line[6:]  # Remove "data: " prefix
                            if data_str == "[DONE]":
                                break
                            
                            try:
                                data = json.loads(data_str)
                                if "error" in data:
                                    st.error(f"❌ Error: {data['error']}")
                                    return None
                                if "content" in data:
                                    answer += data["content"]
                                    placeholder.markdown(answer)
                            except json.JSONDecodeError:
                                pass
                
                # Return the streamed answer - the placeholder has already displayed it
                return answer if answer else None
            
            except requests.exceptions.StreamConsumeError as e:
                st.error("❌ Failed to consume response stream")
                return None
        
        elif response.status_code == 404:
            st.error("❌ Document not found. Please upload it again.")
        elif response.status_code == 400:
            st.error(f"❌ Invalid request: {response.json().get('detail', 'Unknown error')}")
        else:
            st.error(f"❌ Error: {response.json().get('detail', 'Unknown error')}")
        
        return None
    
    except requests.exceptions.Timeout:
        st.error("⏱️ Request timeout. Backend is taking too long to respond.")
        return None
    except requests.exceptions.ConnectionError:
        st.error("🚫 Cannot connect to backend server.")
        return None
    except Exception as e:
        logger.error(f"Chat error: {e}")
        st.error(f"❌ Unexpected error: {str(e)}")
        return None

# Sidebar for upload
with st.sidebar:
    st.header("📁 Document Upload")
    
    # Check API health
    if not check_api_health():
        st.warning("⚠️ Backend server may be offline. Some features may not work.")
    
    uploaded_file = st.file_uploader("Upload T&C PDF", type=["pdf"])
    
    if uploaded_file is not None:
        st.write(f"📄 **File**: {uploaded_file.name}")
        st.write(f"📊 **Size**: {uploaded_file.size / 1024:.1f} KB")
        
        if st.button("🚀 Process Document", type="primary", use_container_width=True):
            result = upload_document(uploaded_file)
            if result:
                file_hash, summary = result
                st.session_state.file_hash = file_hash
                st.session_state.summary = summary
                st.session_state.current_filename = uploaded_file.name
                st.session_state.messages = []
                st.success("✅ Analysis Complete!")
                st.rerun()
    
    if st.session_state.file_hash:
        st.divider()
        st.info(f"📌 Current document: **{st.session_state.current_filename}**")
        if st.button("🔄 Upload New Document", use_container_width=True):
            st.session_state.file_hash = None
            st.session_state.summary = None
            st.session_state.messages = []
            st.session_state.current_filename = None
            st.rerun()

# Main View
if st.session_state.summary:
    # Summary Section
    st.subheader("📋 Structured Summary")
    with st.container(border=True):
        st.markdown(st.session_state.summary)
    
    st.divider()
    
    # Chatbot Section
    st.subheader("💬 Chat with Document (RAG)")
    st.caption("💡 Ask specific questions. Answers are constrained *strictly* to the document context to prevent hallucinations.")
    
    # Display Chat History
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    
    # Input
    if prompt := st.chat_input("E.g., What are the terms for account termination?"):
        # Display user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get bot response
        with st.chat_message("assistant"):
            answer = ask_question(st.session_state.file_hash, prompt)
            if answer:
                st.session_state.messages.append({"role": "assistant", "content": answer})

else:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if uploaded_file is None:
            st.info("👈 **Get started**: Upload a Terms & Conditions PDF document from the sidebar to begin analysis.")
            st.markdown("""
            ### What you can do:
            - 📄 Extract text and tables from PDFs
            - 📊 Get AI-generated summaries with key clauses and risk analysis
            - 💬 Ask questions specific to your document
            - ⚖️ Identify risky or hidden clauses
            """)
        else:
            st.warning("⚠️ Click '🚀 Process Document' in the sidebar to analyze the uploaded file.")
