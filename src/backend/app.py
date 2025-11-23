"""
FastAPI Backend for AI Quiz Application with RAG Integration
"""

from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uvicorn
import os
import contextlib
import shutil
from src.backend.rag import rag_service

# Get the base directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Lifecycle manager
@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Starting up and ingesting documents...")
    try:
        rag_service.ingest_documents()
    except Exception as e:
        print(f"⚠️ Failed to ingest documents on startup: {e}")
    yield
    print("👋 Shutting down...")

app = FastAPI(
    title="AI Quiz API",
    description="Backend API for AI-powered quiz application",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "frontend/static")), name="static")
# Mount documents to serve PDFs
app.mount("/documents", StaticFiles(directory=os.path.join(BASE_DIR, "documents")), name="documents")

# Setup templates
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "frontend/templates"))

# Pydantic models
class QuizQuestion(BaseModel):
    question_id: int
    topic: str
    question: str
    options: List[str]
    correct_answer: int

class AnswerSubmission(BaseModel):
    question_id: int
    user_answer: int
    topic: str

class AnswerResponse(BaseModel):
    is_correct: bool
    topic: str
    feedback: Optional[str] = None
    source_info: Optional[str] = None

class BookSelection(BaseModel):
    book_name: str

class StartQuizResponse(BaseModel):
    session_id: str
    questions: List[QuizQuestion]
    total_questions: int

# In-memory storage for the session
class SessionStore:
    questions: Dict[int, Dict] = {}
    
store = SessionStore()

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/books")
def list_books():
    """List available books for the quiz"""
    books = rag_service.list_books()
    return {"books": books}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload a new document and ingest it"""
    # Security: Check file size (Max 5MB)
    MAX_FILE_SIZE = 5 * 1024 * 1024 # 5MB
    
    # Move to end of file to get size, then reset
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 5MB limit")

    # Security: Check file count (Max 10 files)
    existing_files = [f for f in os.listdir(rag_service.settings.DOCUMENTS_DIR) if f.endswith(('.pdf', '.txt'))]
    if len(existing_files) >= 10:
        raise HTTPException(status_code=400, detail="Maximum file limit (10) reached. Please delete old files.")

    if not file.filename.endswith(('.pdf', '.txt')):
        raise HTTPException(status_code=400, detail="Only PDF and TXT files are allowed")
    
    try:
        file_path = os.path.join(rag_service.settings.DOCUMENTS_DIR, file.filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Trigger ingestion for the new file
        rag_service.ingest_documents()
        
        return {"message": "File uploaded successfully", "filename": file.filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/books/{filename}")
async def delete_book(filename: str):
    """Delete a book and its embeddings"""
    # Basic path safety check
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    success = rag_service.delete_document(filename)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete document")
        
    return {"message": f"Deleted {filename}"}

@app.post("/quiz/generate", response_model=StartQuizResponse)
def generate_quiz(selection: BookSelection):
    """Generate a full quiz for a selected book"""
    
    print(f"📚 Generating quiz for book: {selection.book_name}")
    
    # Generate questions using RAG
    # We ask for 10 questions
    raw_questions = rag_service.generate_quiz_for_book(selection.book_name, num_questions=10)
    
    if not raw_questions:
        raise HTTPException(status_code=500, detail="Failed to generate quiz. Please try again.")

    formatted_questions = []
    store.questions = {} # Clear session
    
    for idx, q in enumerate(raw_questions):
        q_id = idx + 1
        
        # Create response object
        q_obj = QuizQuestion(
            question_id=q_id,
            topic=q["topic"],
            question=q["question"],
            options=q["options"],
            correct_answer=q["correct_answer"]
        )
        formatted_questions.append(q_obj)
        
        # Store for validation
        store.questions[q_id] = {
            "correct_answer": q["correct_answer"],
            "question_text": q["question"],
            "topic": q["topic"],
            "source_ref": q.get("source_ref", selection.book_name),
            "options": q["options"]
        }

    return {
        "session_id": f"sess_{selection.book_name}",
        "questions": formatted_questions,
        "total_questions": len(formatted_questions)
    }

@app.post("/quiz/answer")
def submit_answer(answer: AnswerSubmission):
    """Submit an answer and get AI feedback"""
    stored_q = store.questions.get(answer.question_id)
    
    if not stored_q:
        raise HTTPException(status_code=404, detail="Question not found")
    
    is_correct = answer.user_answer == stored_q["correct_answer"]
    
    response = AnswerResponse(
        is_correct=is_correct,
        topic=stored_q["topic"]
    )
    
    if not is_correct:
        # Get answer texts
        options = stored_q.get("options", [])
        user_text = options[answer.user_answer] if 0 <= answer.user_answer < len(options) else str(answer.user_answer)
        correct_text = options[stored_q["correct_answer"]] if 0 <= stored_q["correct_answer"] < len(options) else str(stored_q["correct_answer"])

        # Get feedback with source
        feedback_data = rag_service.validate_answer(
            question=stored_q["question_text"],
            user_answer=user_text,
            correct_answer=correct_text
        )
        
        response.feedback = feedback_data["feedback"]
        response.source_info = feedback_data["source"]
    
    return response

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
