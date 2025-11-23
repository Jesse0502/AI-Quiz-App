// State
let currentState = {
    questions: [],
    currentQuestionIndex: 0,
    score: 0,
    selectedBook: null,
    incorrectSources: [] // Track sources for wrong answers
};

// DOM Elements
const screens = {
    welcome: document.getElementById('welcome-screen'),
    loading: document.getElementById('loading-screen'),
    quiz: document.getElementById('quiz-screen'),
    results: document.getElementById('results-screen')
};

const pdfModal = document.getElementById('pdf-modal');
const pdfFrame = document.getElementById('pdf-frame');
const closeModal = document.querySelector('.close-modal');

// Initial Setup
document.addEventListener('DOMContentLoaded', () => {
    fetchBooks();

    // Event Listeners
    document.getElementById('submit-btn').addEventListener('click', submitAnswer);
    document.getElementById('next-btn').addEventListener('click', nextQuestion);
    document.getElementById('restart-btn').addEventListener('click', resetApp);
    document.getElementById('upload-btn').addEventListener('click', () => document.getElementById('file-upload').click());
    document.getElementById('file-upload').addEventListener('change', handleFileUpload);

    // Modal Listeners
    closeModal.onclick = () => pdfModal.style.display = "none";
    window.onclick = (event) => {
        if (event.target == pdfModal) pdfModal.style.display = "none";
    }
});

// Navigation
function showScreen(screenName) {
    Object.values(screens).forEach(screen => screen.classList.remove('active'));
    screens[screenName].classList.add('active');
}

// API Calls
async function fetchBooks() {
    try {
        const response = await fetch('/books');
        const data = await response.json();
        renderBooksList(data.books);
    } catch (error) {
        console.error('Error fetching books:', error);
        document.getElementById('books-list').innerHTML = '<p class="error">Failed to load books</p>';
    }
}

async function handleFileUpload(event) {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    const uploadBtn = document.getElementById('upload-btn');
    uploadBtn.innerHTML = '<div class="mini-spinner"></div> Uploading...';
    uploadBtn.disabled = true;

    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error('Upload failed');

        // Refresh list
        await fetchBooks();
        alert('File uploaded successfully! It is now being processed for the quiz.');

    } catch (error) {
        console.error('Error uploading file:', error);
        alert('Failed to upload file.');
    } finally {
        uploadBtn.innerHTML = '<span>📤 Upload Document</span>';
        uploadBtn.disabled = false;
        event.target.value = ''; // Reset input
    }
}

async function startQuiz(bookName) {
    // UI Updates
    currentState.selectedBook = bookName;
    document.querySelectorAll('.book-item').forEach(el => {
        el.classList.toggle('active', el.textContent.trim() === bookName);
    });

    showScreen('loading');

    try {
        const response = await fetch('/quiz/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ book_name: bookName })
        });

        if (!response.ok) throw new Error('Failed to generate quiz');

        const data = await response.json();

        // Reset State
        currentState.questions = data.questions;
        currentState.currentQuestionIndex = 0;
        currentState.score = 0;
        currentState.incorrectSources = [];

        // Reset Sidebar Topics
        document.getElementById('topics-list').innerHTML = '';
        updateMiniScore();

        // Start Quiz
        showScreen('quiz');
        renderQuestion();
        document.getElementById('active-book-badge').textContent = bookName;

    } catch (error) {
        alert('Failed to generate quiz. Please try again.');
        showScreen('welcome');
    }
}

// Rendering
function renderBooksList(books) {
    const container = document.getElementById('books-list');

    if (books.length === 0) {
        container.innerHTML = '<p class="empty-state">No books found. Upload one!</p>';
        return;
    }

    container.innerHTML = books.map(book => `
        <div class="book-item-container">
            <div class="book-item" onclick="startQuiz('${book}')">
                <span class="book-icon">📄</span>
                ${book}
            </div>
            <span class="delete-icon" onclick="deleteBook('${book}', event)">🗑️</span>
        </div>
    `).join('');
}

async function deleteBook(bookName, event) {
    event.stopPropagation();
    if (!confirm(`Are you sure you want to delete "${bookName}"?`)) return;

    try {
        const response = await fetch(`/books/${encodeURIComponent(bookName)}`, {
            method: 'DELETE'
        });

        if (!response.ok) throw new Error('Deletion failed');

        fetchBooks(); // Refresh list
    } catch (error) {
        console.error('Error deleting book:', error);
        alert('Failed to delete book.');
    }
}

function renderQuestion() {
    const question = currentState.questions[currentState.currentQuestionIndex];
    const total = currentState.questions.length;

    // Update Text
    document.getElementById('current-topic').textContent = question.topic;
    document.getElementById('question-text').textContent = question.question;
    document.getElementById('question-counter').textContent =
        `Question ${currentState.currentQuestionIndex + 1} of ${total}`;

    // Progress Bar
    const progress = ((currentState.currentQuestionIndex + 1) / total) * 100;
    document.getElementById('progress-fill').style.width = `${progress}%`;

    // Options
    const optionsContainer = document.getElementById('options-container');
    optionsContainer.innerHTML = question.options.map((opt, idx) => `
        <div class="option-item" onclick="selectOption(${idx})" id="opt-${idx}">
            ${opt}
        </div>
    `).join('');

    // Reset Buttons/Feedback
    document.getElementById('submit-btn').style.display = 'flex'; // flex for icon alignment
    document.getElementById('submit-btn').disabled = true;
    document.getElementById('next-btn').style.display = 'none';
    document.getElementById('feedback-area').style.display = 'none';

    currentState.selectedOption = null;
}

function updateMiniScore() {
    document.getElementById('mini-score').textContent =
        `${currentState.score} / ${currentState.currentQuestionIndex}`;
}

// Interaction
window.selectOption = function (idx) {
    if (document.getElementById('submit-btn').style.display === 'none') return;

    document.querySelectorAll('.option-item').forEach(el => el.classList.remove('selected'));
    document.getElementById(`opt-${idx}`).classList.add('selected');
    document.getElementById('submit-btn').disabled = false;
    currentState.selectedOption = idx;
};

async function submitAnswer() {
    const question = currentState.questions[currentState.currentQuestionIndex];
    const submitBtn = document.getElementById('submit-btn');
    const nextBtn = document.getElementById('next-btn');

    // Disable submit button while loading
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<div class="mini-spinner"></div> Checking...';

    try {
        const response = await fetch('/quiz/answer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                question_id: question.question_id,
                user_answer: currentState.selectedOption,
                topic: question.topic
            })
        });

        const result = await response.json();

        // UI Feedback
        const options = document.querySelectorAll('.option-item');
        options.forEach((opt, idx) => {
            opt.onclick = null;
            opt.style.cursor = 'default';

            if (idx === question.correct_answer) opt.classList.add('correct');
            if (idx === currentState.selectedOption && !result.is_correct) opt.classList.add('wrong');
        });

        // Feedback Text
        const feedbackArea = document.getElementById('feedback-area');
        feedbackArea.style.display = 'block';

        let feedbackHtml = `<p><strong>${result.is_correct ? '✅ Correct' : '❌ Incorrect'}</strong></p>`;

        if (result.feedback && result.feedback !== 'null') {
            feedbackHtml += `<p>${result.feedback}</p>`;
        }

        if (result.source_info && result.source_info !== 'null') {
            // Escape potential quotes in source_info
            const safeSource = result.source_info.replace(/'/g, "\\'");
            feedbackHtml += `<span class="source-ref" onclick="openSource('${safeSource}')">📖 Source: ${result.source_info}</span>`;
        }

        feedbackArea.innerHTML = feedbackHtml;

        // Update Score & Topics
        if (result.is_correct) {
            currentState.score++;
        } else {
            currentState.incorrectSources.push({
                topic: question.topic,
                source: result.source_info || currentState.selectedBook
            });
        }

        addTopicToSidebar(question.topic, result.is_correct);
        updateMiniScore();

        submitBtn.style.display = 'none';
        nextBtn.style.display = 'block';
        submitBtn.textContent = 'Submit Answer';

    } catch (error) {
        console.error('Error submitting answer:', error);
        submitBtn.disabled = false;
        submitBtn.textContent = 'Submit Answer';
        alert('Failed to submit answer. Please try again.');
    }
}

function openSource(sourceInfo) {
    // Assuming format "filename.pdf (Page: 5)" or just "filename.pdf"
    let filename = sourceInfo.split(' (')[0];
    let page = 1;

    // Try to extract page number
    const match = sourceInfo.match(/Page[:\s]+(\d+)/i);
    if (match && match[1]) {
        page = match[1];
    }

    document.getElementById('modal-title').textContent = sourceInfo;
    // Construct URL for browser PDF viewer
    pdfFrame.src = `/documents/${filename}#page=${page}`;
    pdfModal.style.display = "block";
}

function addTopicToSidebar(topic, isCorrect) {
    const container = document.getElementById('topics-list');

    if (container.querySelector('.empty-state')) {
        container.innerHTML = '';
    }

    const div = document.createElement('div');
    div.className = `topic-item ${isCorrect ? 'topic-correct' : 'topic-incorrect'}`;
    div.innerHTML = `
        <span>${topic}</span>
        <span>${isCorrect ? '✅' : '❌'}</span>
    `;
    container.prepend(div);
}

function nextQuestion() {
    currentState.currentQuestionIndex++;

    if (currentState.currentQuestionIndex < currentState.questions.length) {
        renderQuestion();
        updateMiniScore();
    } else {
        finishQuiz();
    }
}

function finishQuiz() {
    showScreen('results');

    document.getElementById('final-score-number').textContent =
        `${currentState.score}/${currentState.questions.length}`;

    const reviewList = document.getElementById('source-review-list');

    if (currentState.incorrectSources.length === 0) {
        reviewList.innerHTML = '<p class="success-msg">🎉 Perfect Score! No review needed.</p>';
    } else {
        reviewList.innerHTML = currentState.incorrectSources.map(item => {
            const safeSource = item.source.replace(/'/g, "\\'");
            return `
            <div class="source-item">
                <strong>${item.topic}</strong>: 
                <span class="source-ref" onclick="openSource('${safeSource}')">${item.source}</span>
            </div>
        `}).join('');
    }
}

function resetApp() {
    currentState = {
        questions: [],
        currentQuestionIndex: 0,
        score: 0,
        selectedBook: null,
        incorrectSources: []
    };

    document.querySelectorAll('.book-item').forEach(el => el.classList.remove('active'));
    document.getElementById('topics-list').innerHTML = '<p class="empty-state">Start a quiz to track topics</p>';
    document.getElementById('mini-score').textContent = '0 / 0';

    showScreen('welcome');
}
