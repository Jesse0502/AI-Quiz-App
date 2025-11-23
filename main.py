import uvicorn
import os
import sys

# Add the project root to python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    print("🚀 Starting StudyNotesAI...")
    print("📍 Server running at: http://localhost:8000")
    
    # Run Uvicorn programmatically
    # We use the import string syntax "src.backend.app:app"
    uvicorn.run("src.backend.app:app", host="0.0.0.0", port=8000, reload=True)
