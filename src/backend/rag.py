import os
from typing import List, Dict, Any, Optional
from langchain_community.document_loaders import (
    DirectoryLoader,
    TextLoader,
    PyPDFLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from src.config import settings
import json
import random

# Output Models
class QuestionSchema(BaseModel):
    question_text: str = Field(description="The question text")
    options: List[str] = Field(description="List of 4 possible answers")
    correct_answer_index: int = Field(description="Index of the correct answer (0-3)")
    topic: str = Field(description="The topic this question relates to")

class QuizSchema(BaseModel):
    questions: List[QuestionSchema] = Field(description="List of 10 generated questions")

class RAGService:
    def __init__(self):
        self.settings = settings
        # 1. Initialize Embeddings (Local - HuggingFace)
        # using all-MiniLM-L6-v2 which is free, fast, and local
        print("🧠 Initializing Local Embeddings (all-MiniLM-L6-v2)...")
        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

        # 2. Initialize LLM (xAI Grok)
        if not settings.XAI_API_KEY:
            print("⚠️ XAI_API_KEY not found. Quiz generation will not work.")
            self.llm = None
        else:
            print("🤖 Initializing xAI Grok...")
            self.llm = ChatOpenAI(
                model="grok-3",  # Updated from grok-beta
                temperature=0.5,
                openai_api_key=settings.XAI_API_KEY,
                openai_api_base=settings.XAI_BASE_URL
            )

        # 3. Initialize Qdrant Client
        if settings.QDRANT_URL:
            print(f"☁️ Connecting to Qdrant Cloud: {settings.QDRANT_URL}")
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY
            )
        else:
            print(f"💻 Connecting to Local Qdrant: {settings.QDRANT_PATH}")
            self.client = QdrantClient(path=settings.QDRANT_PATH)
        
        # 4. Ensure collection exists
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == settings.COLLECTION_NAME for c in collections)
            
            if not exists:
                print(f"📦 Creating collection: {settings.COLLECTION_NAME}")
                self.client.create_collection(
                    collection_name=settings.COLLECTION_NAME,
                    vectors_config=rest.VectorParams(
                        size=384, 
                        distance=rest.Distance.COSINE
                    )
                )
            
            # Check/Create Payload Index for 'metadata.source' (Required for MatchText filter)
            print(f"🔧 Ensuring TEXT index on 'metadata.source'...")
            self.client.create_payload_index(
                collection_name=settings.COLLECTION_NAME,
                field_name="metadata.source",
                field_schema=rest.TextIndexParams(
                    type="text",
                    tokenizer=rest.TokenizerType.WORD,
                    min_token_len=2,
                    max_token_len=20,
                    lowercase=True
                )
            )
        except Exception as e:
            # Ignore if index already exists or other minor error
            print(f"⚠️ Info (Index/Collection check): {e}")

        # 5. Initialize Vector Store
        self.vector_store = QdrantVectorStore(
            client=self.client,
            collection_name=settings.COLLECTION_NAME,
            embedding=self.embeddings,
        )

    def list_books(self) -> List[str]:
        """List available books (filenames) from the documents directory"""
        if not os.path.exists(settings.DOCUMENTS_DIR):
            return []
        
        files = []
        for f in os.listdir(settings.DOCUMENTS_DIR):
            if f.endswith('.pdf') or f.endswith('.txt'):
                files.append(f)
        return files

    def load_documents(self) -> List[Any]:
        """Load documents from the documents directory"""
        if not os.path.exists(settings.DOCUMENTS_DIR):
            os.makedirs(settings.DOCUMENTS_DIR)
            return []

        loaders = [
            DirectoryLoader(settings.DOCUMENTS_DIR, glob="**/*.pdf", loader_cls=PyPDFLoader),
            DirectoryLoader(settings.DOCUMENTS_DIR, glob="**/*.txt", loader_cls=TextLoader),
        ]
        
        documents = []
        for loader in loaders:
            try:
                documents.extend(loader.load())
            except Exception as e:
                print(f"Error loading documents: {e}")
                
        return documents

    def ingest_documents(self):
        """Ingest documents into Qdrant"""
        try:
            count = self.client.count(collection_name=settings.COLLECTION_NAME)
            if count.count > 0:
                print(f"✅ Documents already indexed ({count.count} vectors). Skipping ingestion.")
                return
        except:
            pass
            
        print("🔄 Loading documents...")
        docs = self.load_documents()
        
        if not docs:
            print("⚠️ No documents found to ingest.")
            return

        print(f"📄 Found {len(docs)} documents. Splitting...")
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            add_start_index=True,
        )
        splits = text_splitter.split_documents(docs)
        
        print(f"🧩 Created {len(splits)} chunks. Indexing to Qdrant...")
        
        self.vector_store.add_documents(documents=splits)
        print("✅ Ingestion complete.")

    def delete_document(self, filename: str):
        """Delete a document from storage and Qdrant"""
        # 1. Delete from Disk
        file_path = os.path.join(settings.DOCUMENTS_DIR, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"🗑️ Deleted file: {filename}")
        else:
            print(f"⚠️ File not found on disk: {filename}")

        # 2. Delete from Qdrant (Filter by source matching filename)
        # We use the same MatchText filter we use for retrieval
        try:
            # Qdrant client deletion
            self.client.delete(
                collection_name=settings.COLLECTION_NAME,
                points_selector=rest.FilterSelector(
                    filter=rest.Filter(
                        must=[
                            rest.FieldCondition(
                                key="metadata.source",
                                match=rest.MatchText(text=filename)
                            )
                        ]
                    )
                )
            )
            print(f"🗑️ Deleted vectors for: {filename}")
            return True
        except Exception as e:
            print(f"❌ Error deleting vectors: {e}")
            return False

    def extract_topics(self) -> List[str]:
        """Fallback for topics"""
        return ["Chapter 1", "Chapter 2", "Key Concepts"]

    def generate_quiz_for_book(self, book_name: str, num_questions: int = 10) -> List[Dict]:
        """Generate a full quiz for a specific book"""
        if not self.llm or not self.vector_store:
            print("⚠️ Cannot generate quiz: AI/Vector Store not initialized.")
            return []

        # Define Qdrant Filter to restrict search to this book only
        from qdrant_client.http import models as rest
        
        retriever = self.vector_store.as_retriever(
            search_kwargs={
                "k": 15,
                "filter": rest.Filter(
                    must=[
                        rest.FieldCondition(
                            key="metadata.source",
                            match=rest.MatchText(text=book_name) # Using MatchText for partial/filename match
                        )
                    ]
                )
            }
        )
        
        # We query for general concepts to get a good spread of chunks
        docs = retriever.invoke(f"important concepts and summary of {book_name}")
        
        print(f"🔍 Filtering for book: {book_name}")
        for i, doc in enumerate(docs):
            print(f"  📄 Doc {i} Source: {doc.metadata.get('source', 'Unknown')}")

        if not docs:
            print(f"⚠️ No docs found for {book_name} (Filtered). Trying fallback retrieval.")
            # Fallback: maybe path mismatch? Try retrieval without filter but stricter query
            retriever = self.vector_store.as_retriever(search_kwargs={"k": 10})
            docs = retriever.invoke(f"detailed summary of {book_name}")
        context = "\n\n".join([d.page_content for d in docs])
        
        # 2. Generate JSON Quiz
        parser = JsonOutputParser(pydantic_object=QuizSchema)
        
        prompt = ChatPromptTemplate.from_template(
            """
            You are an expert quiz generator. Based on the provided context from '{book_name}', create a quiz.
            
            Generate exactly {num_questions} multiple-choice questions.
            
            Requirements:
            1. Questions must cover different topics found in the text.
            2. Provide 4 options for each question.
            3. Indicate the correct answer index (0-3).
            4. Assign a specific topic name to each question.
            5. Return a VALID JSON object with a 'questions' list.

            Context:
            {context}
            
            {format_instructions}
            """
        )

        chain = prompt | self.llm | parser
        
        try:
            result = chain.invoke({
                "book_name": book_name,
                "num_questions": num_questions,
                "context": context,
                "format_instructions": parser.get_format_instructions()
            })
            
            questions = result.get('questions', [])
            
            processed_questions = []
            for q in questions:
                processed_questions.append({
                    "question": q['question_text'],
                    "options": q['options'],
                    "correct_answer": q['correct_answer_index'],
                    "topic": q['topic'],
                    "source_ref": book_name 
                })
                
            return processed_questions
            
        except Exception as e:
            print(f"Error generating quiz: {e}")
            return []

    def validate_answer(self, question: str, user_answer: str, correct_answer: str) -> Dict[str, str]:
        """Generate feedback and find source"""
        if not self.llm or not self.vector_store:
            return {"feedback": "AI service unavailable", "source": "Unknown"}
            
        retriever = self.vector_store.as_retriever(search_kwargs={"k": 1})
        docs = retriever.invoke(question)
        
        context_chunk = docs[0].page_content if docs else "Context not found"
        source_doc = docs[0].metadata.get('source', 'Unknown Document') if docs else "Unknown"
        page_num = docs[0].metadata.get('page', 'N/A') if docs else "N/A"
        
        prompt = ChatPromptTemplate.from_template(
            """
            Explain why the answer is correct or incorrect based on the context.
            Question: {question}
            User Answer: {user_answer}
            Correct Answer: {correct_answer}
            
            Context: {context}
            
            Keep explanation under 2 sentences.
            """
        )
        
        chain = prompt | self.llm | StrOutputParser()
        feedback = chain.invoke({
            "question": question, 
            "user_answer": user_answer, 
            "correct_answer": correct_answer,
            "context": context_chunk
        })
        
        source_info = f"{os.path.basename(source_doc)} (Page/Section: {page_num})"
        
        return {
            "feedback": feedback,
            "source": source_info
        }

rag_service = RAGService()
