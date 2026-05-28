from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from .services import process_pdf, ask_question, ask_question_streaming, PDFProcessingError, DocumentNotFoundError
import logging
from typing import Optional
import json

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="T&C Analyzer API", version="1.0.0")

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

class ChatRequest(BaseModel):
    file_hash: str = Field(..., description="Hash of the uploaded PDF")
    question: str = Field(..., min_length=1, max_length=1000, description="Question about the document")

class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload and process a PDF document for T&C analysis."""
    try:
        if not file.filename.lower().endswith('.pdf'):
            logger.warning(f"Invalid file type attempted: {file.filename}")
            raise HTTPException(status_code=400, detail="Only PDF files are supported.")
        
        content = await file.read()
        
        if len(content) > MAX_FILE_SIZE:
            logger.warning(f"File too large: {len(content)} bytes")
            raise HTTPException(status_code=413, detail=f"File too large. Maximum size is {MAX_FILE_SIZE / (1024*1024):.0f} MB.")
        
        if len(content) == 0:
            logger.warning("Empty file uploaded")
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        
        logger.info(f"Processing PDF: {file.filename} ({len(content)} bytes)")
        file_hash, summary = process_pdf(content, file.filename)
        
        logger.info(f"Successfully processed PDF with hash: {file_hash}")
        return {"file_hash": file_hash, "summary": summary}
    
    except HTTPException:
        raise
    except PDFProcessingError as e:
        logger.error(f"PDF processing error: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to process PDF: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error processing PDF: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while processing PDF.")

@app.post("/chat")
async def chat(request: ChatRequest):
    """Ask a question about an uploaded document."""
    try:
        if not request.file_hash or not request.file_hash.strip():
            raise HTTPException(status_code=400, detail="file_hash is required.")
        
        if not request.question or not request.question.strip():
            raise HTTPException(status_code=400, detail="question is required.")
        
        logger.info(f"Chat request for file_hash: {request.file_hash}")
        answer = ask_question(request.file_hash, request.question)
        
        return {"answer": answer}
    
    except DocumentNotFoundError as e:
        logger.warning(f"Document not found: {e}")
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in chat: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while processing your question.")

@app.post("/chat-stream")
async def chat_stream(request: ChatRequest):
    """Ask a question about an uploaded document with streaming response."""
    try:
        if not request.file_hash or not request.file_hash.strip():
            raise HTTPException(status_code=400, detail="file_hash is required.")
        
        if not request.question or not request.question.strip():
            raise HTTPException(status_code=400, detail="question is required.")
        
        logger.info(f"Streaming chat request for file_hash: {request.file_hash}")
        
        async def stream_response():
            try:
                for chunk in ask_question_streaming(request.file_hash, request.question):
                    if chunk:
                        yield f"data: {json.dumps({'content': chunk})}\n\n"
                yield "data: [DONE]\n\n"
            except DocumentNotFoundError as e:
                logger.warning(f"Document not found: {e}")
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            except Exception as e:
                logger.error(f"Error in streaming chat: {e}", exc_info=True)
                yield f"data: {json.dumps({'error': 'Failed to process question'})}\n\n"
        
        return StreamingResponse(stream_response(), media_type="text/event-stream")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting up stream: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while setting up stream.")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}
