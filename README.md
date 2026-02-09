# Ebook Management System (v1.0.0)

A powerful, automated ebook organizer that categorizes your library by **Topic** and **Difficulty**. Now features a modern **Web Dashboard** for real-time management and reading progress tracking.

## Features

### 🖥️ Web Dashboard
- **Visual Library**: Browse books with automatically extracted covers.
- **Smart Grouping**: Books are organized by Topic (e.g., Python, Go) and Difficulty (Easy, Medium, Hard).
- **Real-Time Updates**: Just drop a file into the source folder, and watch it appear instantly.
- **Reading Tracking**: Click a book to read. The system tracks your progress (Unread -> Reading -> Read).
- **Filtering**: Filter your view by reading status.

### 🤖 Automation Core
- **Topic Classification**: Uses filename keywords and content analysis.
- **Difficulty Scoring**: Flesch-Kincaid Grade Level analysis.
- **File Watcher**: Powered by `watchdog` to monitor filesystem events.

## Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/yourusername/ebook-sorter.git
    cd ebook-sorter
    ```

2.  **Create a virtual environment**:
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

### 🚀 Web Server (Recommended)
Start the web dashboard and background file watcher:
```bash
python web_app.py
```
- Open **http://localhost:8000** in your browser.
- Drop PDF/EPUB files into the `ebook_random` folder.
- They will be automatically moved to `ebook_sorted` and appear on the dashboard.

### 💻 CLI Tool
Legacy command-line usage is still supported:
```bash
python main.py /path/to/source /path/to/output --move
```

## Project Structure
- `web_app.py`: FastAPI backend & background watcher.
- `sorter.py`: Core logic for text extraction and classification.
- `database.py`: SQLite models (stores metadata & reading progress).
- `templates/`: HTML frontend.
- `static/`: CSS and cached cover images.

## License
MIT
