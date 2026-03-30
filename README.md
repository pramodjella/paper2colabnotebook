# Paper2Notebook

Paper2Notebook is a powerful web application powered by **FastAPI** and **Google Gemini 3.1 Flash**. It instantly converts any research paper from ArXiv into an educational, deeply interactive Google Colab notebook. This allows students and researchers to execute, learn, and experiment with the concepts within the paper interactively.

## Features

- **Instant Conversion**: Input an ArXiv link or ID to generate a fully annotated Google Colab Notebook.
- **Powered by Gemini AI**: Leverages the context window and speed of Google's Gemini 3.1 model to build well-explained sections for the notebook.
- **Multiple Modes & Audiences**: Choose between "Deep Mathematical Analysis" or "Conceptual Overview," and select target audiences like undergraduate students or seasoned researchers.
- **Real-time Progress Streaming**: A sleek, animated vanilla JavaScript/CSS UI utilizing Server-Sent Events (SSE) to display real-time progress while generating the notebook.

## Getting Started

### Prerequisites

- Python 3.10+
- An active [Google Gemini API Key](https://aistudio.google.com/)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/pramodjella/paper2colabnotebook.git
   cd paper2colabnotebook
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

### Running the Application

Start the local FastAPI development server:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Once the server is running, navigate to [http://127.0.0.1:8000](http://127.0.0.1:8000) in your web browser.

## Technologies Used

- **Backend:** FastAPI, Python, PyMuPDF (PyMuPDF)
- **AI Integration:** Google GenAI SDK (`google-genai`)
- **Frontend:** Vanilla HTML5, CSS3, JavaScript
