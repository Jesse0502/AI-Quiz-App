# 🧠 AI Quiz App - Study Notes Assistant

An AI-powered quiz application that tests your knowledge on study materials using RAG (Retrieval Augmented Generation).

## 🎯 Features

- **Interactive UI**: Clean HTML/CSS/JS interface served by FastAPI
- **Smart Topic Tracking**: Visual feedback with color-coded topics
- **Real-time Feedback**: Instant results and study suggestions
- **Page References**: Direct links to study material pages
- **FastAPI Backend**: Single application serving both API and frontend

## 🏗️ Architecture

```
studynotesai/
├── src/
│   ├── backend/         # FastAPI backend + Static file serving
│   │   └── app.py
│   ├── frontend/        # Frontend assets
│   │   ├── static/
│   │   └── templates/
│   ├── documents/       # (Future) Uploaded documents
│   └── models/          # (Future) AI/ML models
├── main.py              # Application entry point
├── requirements.txt
├── pyproject.toml
└── README.md
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Application

```bash
python main.py
```

The server will start at **http://localhost:8000**

### 3. Use the App

Open your browser and navigate to:
**http://localhost:8000**

## 🎮 How to Use

1. **Start Quiz**: Click "Start Quiz" on the welcome screen
2. **Answer**: Select your answer and submit
3. **Get Feedback**: See if you were right or wrong, with suggestions
4. **Track**: Watch the sidebar topics update (Green ✅ / Red ❌)
5. **Review**: See your final score and topics to review at the end

## 🛠️ Tech Stack

- **Backend**: FastAPI
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Template Engine**: Jinja2
- **Server**: Uvicorn

## 🔮 Future Integration

- 🤖 LangChain for question generation
- 📚 RAG for document analysis
- 🔍 ChromaDB for vector storage
- ✨ OpenAI for intelligent feedback
