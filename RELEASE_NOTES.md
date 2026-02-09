# Release Notes

## v1.0.0 - Web Management System

This release transforms the Ebook Sorter from a simple CLI tool into a full-featured Web Management System.

### New Features
*   **Web Dashboard**: A responsive web interface to browse your library.
*   **Real-Time Automation**:
    *   Monitors a source folder (`ebook_random`) for new files.
    *   Automatically classifies, moves, and indexes new PDF/EPUB files.
*   **Smart Classification**:
    *   **Topic Detection**: Uses filename keywords and content analysis.
    *   **Difficulty Scoring**: Flesch-Kincaid analysis to tag books as Easy, Medium, or Hard.
*   **Visual Library**:
    *   **Cover Extraction**: Automatically extracts covers from PDF and EPUB files.
    *   **Grouping**: Books are grouped by Topic and Difficulty.
*   **Reading Progress**:
    *   Click to read books in the browser.
    *   Tracks reading status (Unread, Reading, Read).
    *   Filter visual library by reading status.

### Technical Improvements
*   **Backend**: Migrated to FastAPI + SQLite.
*   **Architecture**: Event-driven file watcher using `watchdog`.
*   **Deployment**: Docker-ready structure (pending Dockerfile).

### Breaking Changes
*   The CLI usage remains supported but the primary mode is now the Web Server (`python web_app.py`).
*   Requires new dependencies: `fastapi`, `uvicorn`, `watchdog`, `sqlalchemy`.
