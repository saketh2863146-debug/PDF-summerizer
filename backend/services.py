import os
import hashlib
import logging
from typing import Tuple
from pathlib import Path
import pdfplumber
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_nvidia_ai_endpoints import ChatNVIDIA, NVIDIAEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.prompts import ChatPromptTemplate
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
load_dotenv()

# Custom Exceptions
class PDFProcessingError(Exception):
    """Raised when PDF processing fails."""
    pass

class DocumentNotFoundError(Exception):
    """Raised when a document is not found."""
    pass

class LLMInitializationError(Exception):
    """Raised when LLM initialization fails."""
    pass

# Configuration
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
RETRIEVAL_K = 5
MAX_TEXT_LENGTH = 100000
LLM_TEMPERATURE = 0.2
LLM_TOP_P = 1.0
LLM_MAX_TOKENS = 16384

# Initialize LLM and Embeddings
try:
    api_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise LLMInitializationError("No API key found. Set NVIDIA_API_KEY or OPENAI_API_KEY.")
    
    llm = ChatNVIDIA(
        model="qwen/qwen3-next-80b-a3b-instruct",
        api_key=api_key,
        temperature=LLM_TEMPERATURE,
        top_p=LLM_TOP_P,
        max_completion_tokens=LLM_MAX_TOKENS,
    )
    embeddings = NVIDIAEmbeddings(api_key=api_key)
    logger.info("LLM and embeddings initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize LLM: {e}")
    raise LLMInitializationError(f"Failed to initialize LLM: {e}")

def get_file_hash(file_content: bytes) -> str:
    """Generate SHA-256 hash of file content."""
    return hashlib.sha256(file_content).hexdigest()

def extract_pdf_content(file_path: str) -> str:
    """
    Extracts both text and tabular data from the PDF.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        Combined text and table content from PDF
        
    Raises:
        PDFProcessingError: If PDF extraction fails
    """
    try:
        text_content = ""
        with pdfplumber.open(file_path) as pdf:
            if not pdf.pages:
                raise PDFProcessingError("PDF contains no pages.")
            
            for page_num, page in enumerate(pdf.pages, 1):
                # Extract plain text
                page_text = page.extract_text()
                if page_text:
                    text_content += page_text + "\n"
                
                # Extract tables
                tables = page.extract_tables()
                if tables:
                    for table in tables:
                        text_content += "\n[Extracted Table]\n"
                        for row in table:
                            row_data = [str(cell).replace("\n", " ") if cell is not None else "" for cell in row]
                            text_content += " | ".join(row_data) + "\n"
                        text_content += "\n"
        
        if not text_content.strip():
            raise PDFProcessingError("Could not extract any text from PDF.")
        
        logger.info(f"Extracted {len(text_content)} characters from PDF")
        return text_content
    except pdfplumber.exceptions.PDFException as e:
        raise PDFProcessingError(f"Invalid PDF format: {e}")
    except Exception as e:
        raise PDFProcessingError(f"Failed to extract PDF content: {e}")

def process_pdf(file_content: bytes, filename: str = "document.pdf") -> Tuple[str, str]:
    """
    Process PDF: extract text, create embeddings, and generate summary.
    
    Args:
        file_content: Binary content of PDF
        filename: Original filename for logging
        
    Returns:
        Tuple of (file_hash, summary)
        
    Raises:
        PDFProcessingError: If processing fails
    """
    try:
        file_hash = get_file_hash(file_content)
        doc_dir = os.path.join(DATA_DIR, file_hash)
        summary_path = os.path.join(doc_dir, "summary.md")
        pdf_path = os.path.join(doc_dir, "document.pdf")
        faiss_path = os.path.join(doc_dir, "faiss_index")

        # If already processed, return existing files
        if os.path.exists(doc_dir) and os.path.exists(summary_path) and os.path.exists(faiss_path):
            logger.info(f"Returning cached result for {file_hash}")
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    summary = f.read()
                return file_hash, summary
            except Exception as e:
                logger.warning(f"Failed to read cached summary: {e}, reprocessing...")

        os.makedirs(doc_dir, exist_ok=True)
        
        # Save PDF
        with open(pdf_path, "wb") as f:
            f.write(file_content)
        logger.info(f"Saved PDF to {pdf_path}")

        # Extract content
        extracted_text = extract_pdf_content(pdf_path)
        
        # Text chunking
        logger.info("Creating text chunks...")
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", " ", ""]
        )
        chunks = text_splitter.split_text(extracted_text)
        
        if not chunks:
            raise PDFProcessingError("Failed to create text chunks.")
        
        logger.info(f"Created {len(chunks)} chunks from PDF")
        
        # Store in FAISS
        logger.info("Creating FAISS embeddings...")
        vectorstore = FAISS.from_texts(chunks, embeddings)
        vectorstore.save_local(faiss_path)
        logger.info(f"Saved FAISS index to {faiss_path}")

        # Generate Summary
        logger.info("Generating document summary...")
        summary_prompt = """
        Analyze the following extracted text from a Terms & Conditions document.
        Generate a structured summary highlighting important details.
        
        You MUST include these headers as bullet points:
        - Key Clauses
        - User Obligations
        - Company Rights
        - Fees / Charges (if present)
        - Termination Conditions
        - Hidden / Risky Clauses (Important: explicitly point out any aggressive liability waivers, forced arbitrations, etc.)
        - Important Deadlines or Conditions

        Make it clear, concise, and easy to read.
        
        Document Text:
        {text}
        """
        
        truncated_text = extracted_text[:MAX_TEXT_LENGTH]
        
        response = llm.invoke([HumanMessage(content=summary_prompt.format(text=truncated_text))])
        summary = response.content

        # Save summary locally
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(summary)
        logger.info(f"Saved summary to {summary_path}")

        return file_hash, summary
    
    except PDFProcessingError:
        raise
    except Exception as e:
        logger.error(f"Unexpected error processing PDF: {e}", exc_info=True)
        raise PDFProcessingError(f"Unexpected error: {e}")

def ask_question(file_hash: str, question: str) -> str:
    """
    Answer a question based on the uploaded document using RAG.
    
    Args:
        file_hash: Hash of the processed document
        question: User question
        
    Returns:
        Answer based on document context
        
    Raises:
        DocumentNotFoundError: If document is not found
    """
    try:
        doc_dir = os.path.join(DATA_DIR, file_hash)
        faiss_path = os.path.join(doc_dir, "faiss_index")
        
        if not os.path.exists(faiss_path):
            logger.warning(f"Document not found for hash: {file_hash}")
            raise DocumentNotFoundError("Document data not found. Please upload it again.")
        
        logger.info(f"Loading FAISS index for {file_hash}")
        vectorstore = FAISS.load_local(faiss_path, embeddings, allow_dangerous_deserialization=True)
        retriever = vectorstore.as_retriever(search_kwargs={"k": RETRIEVAL_K})

        # Strict RAG system prompt
        system_prompt = (
            "You are a helpful, strict legal assistant reading a Terms & Conditions document. "
            "Answer the user's question STRICTLY based on the provided context from the uploaded document. "
            "If the answer is not contained in the context, say 'I cannot answer this question based on the provided document.' "
            "Do not hallucinate, make assumptions, or use outside knowledge.\n\n"
            "Context:\n{context}"
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
        ])

        question_answer_chain = create_stuff_documents_chain(llm, prompt)
        rag_chain = create_retrieval_chain(retriever, question_answer_chain)

        logger.info(f"Processing question: {question[:50]}...")
        response = rag_chain.invoke({"input": question})
        
        return response["answer"]
    
    except DocumentNotFoundError:
        raise
    except Exception as e:
        logger.error(f"Error answering question: {e}", exc_info=True)
        raise PDFProcessingError(f"Failed to process your question: {e}")

def ask_question_streaming(file_hash: str, question: str):
    """
    Answer a question based on the uploaded document using RAG with streaming.
    Yields response chunks as they are generated.
    
    Args:
        file_hash: Hash of the processed document
        question: User question
        
    Yields:
        Response chunks as strings
        
    Raises:
        DocumentNotFoundError: If document is not found
    """
    try:
        doc_dir = os.path.join(DATA_DIR, file_hash)
        faiss_path = os.path.join(doc_dir, "faiss_index")
        
        if not os.path.exists(faiss_path):
            logger.warning(f"Document not found for hash: {file_hash}")
            raise DocumentNotFoundError("Document data not found. Please upload it again.")
        
        logger.info(f"Loading FAISS index for {file_hash}")
        vectorstore = FAISS.load_local(faiss_path, embeddings, allow_dangerous_deserialization=True)
        retriever = vectorstore.as_retriever(search_kwargs={"k": RETRIEVAL_K})

        system_prompt = (
            "You are a helpful, strict legal assistant reading a Terms & Conditions document. "
            "Answer the user's question STRICTLY based on the provided context from the uploaded document. "
            "If the answer is not contained in the context, say 'I cannot answer this question based on the provided document.' "
            "Do not hallucinate, make assumptions, or use outside knowledge.\n\n"
            "Context:\n{context}"
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
        ])

        question_answer_chain = create_stuff_documents_chain(llm, prompt)
        rag_chain = create_retrieval_chain(retriever, question_answer_chain)

        logger.info(f"Processing streaming question: {question[:50]}...")
        
        # Stream the response
        for chunk in rag_chain.stream({"input": question}):
            if "answer" in chunk:
                yield chunk["answer"]
    
    except DocumentNotFoundError:
        raise
    except Exception as e:
        logger.error(f"Error in streaming answer: {e}", exc_info=True)
        raise PDFProcessingError(f"Failed to process your question: {e}")
