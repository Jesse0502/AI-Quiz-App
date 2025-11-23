import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Fix for "leaked semaphore" warning on macOS with HuggingFace/Tokenizers
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# Explicitly load .env from the project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env_path = os.path.join(BASE_DIR, ".env")
load_dotenv(env_path)

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "StudyNotesAI"
    DEBUG: bool = True
    
    # xAI (Grok) Settings
    XAI_API_KEY: str = os.getenv("XAI_API_KEY", "")
    XAI_BASE_URL: str = "https://api.x.ai/v1"
    
    # Qdrant Cloud Settings
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    COLLECTION_NAME: str = os.getenv("QDRANT_COLLECTION_NAME", "books_collection_minilm")
    
    # Paths
    DOCUMENTS_DIR: str = os.path.join(BASE_DIR, "src/documents")

settings = Settings()
